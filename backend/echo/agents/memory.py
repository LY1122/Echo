"""Memory Agent — episodic-memory ingestion pipeline.

Design pattern: sequential tool-use pipeline with idempotent writes.
For each diary entry:

  1. Vision describe (skip gracefully if image missing)
  2. Compose embed-able text = diary text + image description
  3. Chunk only if > 800 tokens (per-diary by default; long entries auto-split)
  4. Embed (OpenAI)
  5. Upsert into vector store (per-tenant collection)
  6. Extract entities → write nodes/edges into Context Graph
  7. Persist graph (incremental pickle)

Rationale for per-diary-by-default:
- a typical diary is 2-5 sentences
- chunking 200/50 over short diaries creates fragmented chunks where each loses
  the date / location context, hurting retrieval
- when an entry is genuinely long we still split

Production additions documented in `docs/final_report.md` § Future Work:
- Async pipeline (Memory Agent emits events to a queue, workers consume)
- Sentence-window chunking for >2k token entries
- Embedding cache by content hash
- Idempotency keys, dead-letter queue
"""
from __future__ import annotations

from langchain_text_splitters import RecursiveCharacterTextSplitter

from ..core import get_logger
from ..core.schemas import DiaryEntry, GraphEdge, GraphNode, MemoryChunk
from ..memory import get_diary_store, get_graph_store, get_profile_store, get_vector_store
from ..tools import (
    describe_image_or_skip,
    description_to_text,
    extract_entities,
    get_embedder,
)

logger = get_logger(__name__)

# Long-diary safety net only — most entries embed as one chunk.
LONG_DIARY_THRESHOLD = 800  # rough chars; ~600 tokens for zh
_splitter = RecursiveCharacterTextSplitter(
    chunk_size=500, chunk_overlap=80, separators=["\n\n", "\n", "。", "！", "？", " ", ""]
)


def _compose_embed_text(entry: DiaryEntry) -> str:
    parts = [f"[日期] {entry.date}"]
    if entry.location:
        parts.append(f"[地点] {entry.location}")
    parts.append(f"[日记]\n{entry.text}")
    if entry.image_description:
        parts.append(entry.image_description)
    return "\n".join(parts)


def _chunk_if_long(diary_id: str, text: str) -> list[tuple[str, str]]:
    if len(text) <= LONG_DIARY_THRESHOLD:
        return [(f"{diary_id}::0", text)]
    pieces = _splitter.split_text(text)
    return [(f"{diary_id}::{i}", p) for i, p in enumerate(pieces)]


def _ensure_pet_root(user_id: str, pet_id: str) -> None:
    """Ensure the Pet root node exists in the graph (idempotent)."""
    profile = get_profile_store().get(user_id, pet_id)
    label = profile.name if profile else pet_id
    graph = get_graph_store()
    if graph.find_by_type_and_label(user_id, pet_id, "Pet", label):
        return
    graph.add_node(
        GraphNode(
            node_id=f"pet::{pet_id}",
            node_type="Pet",
            label=label,
            user_id=user_id,
            pet_id=pet_id,
        )
    )


def _safe_node_id(prefix: str, label: str) -> str:
    cleaned = "".join(c if c.isalnum() else "_" for c in label).strip("_")
    return f"{prefix}::{cleaned[:40] or 'unknown'}"


def ingest_diary(entry: DiaryEntry) -> dict:
    """End-to-end ingestion of a single diary entry.

    Returns a summary dict of what landed where (used by API responses + demo logs).
    """
    log = logger.bind(diary_id=entry.diary_id, user_id=entry.user_id, pet_id=entry.pet_id)
    log.info("ingest_started")

    # -- 0. Persist raw diary text (canonical store) --
    diary_store = get_diary_store()

    # -- 1. Vision (optional) --
    img_desc = describe_image_or_skip(entry.photo_path)
    if img_desc:
        entry.image_description = description_to_text(img_desc)

    diary_store.save(entry)

    # -- 2. Compose --
    embed_text = _compose_embed_text(entry)

    # -- 3. Chunk --
    chunks_raw = _chunk_if_long(entry.diary_id, embed_text)
    log.info("chunked", n=len(chunks_raw))

    # -- 4. Embed --
    embedder = get_embedder()
    embeddings = embedder.embed([t for _, t in chunks_raw])

    # -- 5. Upsert into vector store --
    chunks: list[MemoryChunk] = [
        MemoryChunk(
            chunk_id=cid,
            diary_id=entry.diary_id,
            user_id=entry.user_id,
            pet_id=entry.pet_id,
            text=text,
            metadata={
                "date": entry.date,
                "location": entry.location or "",
                "tags": entry.tags or [],
                "has_photo": bool(entry.photo_path),
            },
        )
        for (cid, text) in chunks_raw
    ]
    get_vector_store().upsert(chunks, embeddings)

    # -- 6. Extract entities → graph --
    profile = get_profile_store().get(entry.user_id, entry.pet_id)
    pet_name = profile.name if profile else entry.pet_id
    extracted = extract_entities(entry.text, pet_name)

    # update entry's metadata with what we extracted
    entry.location = entry.location or (extracted["places"][0] if extracted["places"] else None)
    entry.activities = entry.activities or extracted["activities"]
    entry.emotions = entry.emotions or extracted["emotions"]
    entry.people = entry.people or extracted["people"]
    diary_store.save(entry)  # save again with enriched metadata

    graph = get_graph_store()
    _ensure_pet_root(entry.user_id, entry.pet_id)

    # Diary node
    diary_node_id = f"diary::{entry.diary_id}"
    graph.add_node(
        GraphNode(
            node_id=diary_node_id,
            node_type="DiaryEntry",
            label=entry.diary_id,
            user_id=entry.user_id,
            pet_id=entry.pet_id,
            properties={"date": entry.date, "text_preview": entry.text[:80]},
        )
    )
    # Date node
    date_node_id = _safe_node_id("date", entry.date)
    graph.add_node(
        GraphNode(
            node_id=date_node_id, node_type="Date", label=entry.date,
            user_id=entry.user_id, pet_id=entry.pet_id,
        )
    )
    graph.add_edge(
        GraphEdge(
            src=diary_node_id, dst=date_node_id, edge_type="OCCURRED_ON",
            user_id=entry.user_id, pet_id=entry.pet_id,
        )
    )

    # Place / Activity / Emotion / Person nodes
    type_map = {
        "places": ("Place", "MENTIONS_PLACE"),
        "activities": ("Activity", "MENTIONS_ACTIVITY"),
        "emotions": ("Emotion", "MENTIONS_EMOTION"),
        "people": ("Person", "MENTIONS_PERSON"),
    }
    for key, (ntype, etype) in type_map.items():
        for label in extracted.get(key, []) or []:
            if not label or not label.strip():
                continue
            nid = _safe_node_id(ntype.lower(), label)
            graph.add_node(
                GraphNode(
                    node_id=nid, node_type=ntype, label=label,
                    user_id=entry.user_id, pet_id=entry.pet_id,
                )
            )
            graph.add_edge(
                GraphEdge(
                    src=diary_node_id, dst=nid, edge_type=etype,
                    user_id=entry.user_id, pet_id=entry.pet_id,
                )
            )

    # Photo node if any
    if entry.photo_path:
        photo_id = _safe_node_id("photo", entry.diary_id)
        graph.add_node(
            GraphNode(
                node_id=photo_id, node_type="Photo", label=entry.photo_path,
                user_id=entry.user_id, pet_id=entry.pet_id,
            )
        )
        graph.add_edge(
            GraphEdge(
                src=diary_node_id, dst=photo_id, edge_type="HAS_PHOTO",
                user_id=entry.user_id, pet_id=entry.pet_id,
            )
        )

    graph.persist()

    summary = {
        "diary_id": entry.diary_id,
        "n_chunks": len(chunks),
        "image_described": bool(img_desc),
        "extracted": {
            "places": extracted["places"],
            "activities": extracted["activities"],
            "emotions": extracted["emotions"],
            "people": extracted["people"],
        },
    }
    log.info("ingest_done", **summary)
    return summary


def ingest_profile_into_graph(user_id: str, pet_id: str) -> int:
    """Seed the graph with profile-derived HAS_TRAIT edges (favorite places etc.)
    so retrieval has grounding even before any diaries are ingested.
    """
    profile = get_profile_store().get(user_id, pet_id)
    if not profile:
        return 0
    graph = get_graph_store()
    _ensure_pet_root(user_id, pet_id)
    pet_root = f"pet::{pet_id}"
    n = 0
    for ntype, items in (
        ("Place", profile.favorite_places),
        ("Activity", profile.favorite_activities),
        ("Person", profile.key_people),
    ):
        for label in items:
            nid = _safe_node_id(ntype.lower(), label)
            graph.add_node(
                GraphNode(
                    node_id=nid, node_type=ntype, label=label,
                    user_id=user_id, pet_id=pet_id,
                )
            )
            graph.add_edge(
                GraphEdge(
                    src=pet_root, dst=nid, edge_type="HAS_TRAIT",
                    user_id=user_id, pet_id=pet_id,
                )
            )
            n += 1
    graph.persist()
    return n
