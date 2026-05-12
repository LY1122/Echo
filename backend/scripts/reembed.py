"""Re-embed all diaries with the currently-configured embedding provider.

When to use:
- You switched `ECHO_EMBEDDING_PROVIDER` (e.g. local → google) → vectors have
  a new dimensionality and the old chroma collection is stale.
- You changed how text is composed for embedding (e.g. new vision prompt).

Why this is separate from `bootstrap_seed`:
- bootstrap re-runs vision (paid + slow) + entity extraction (paid + slow).
  Those outputs are already stable in DiaryStore. Re-embedding only needs the
  composed text → cheap and fast (single API call per chunk, in batches).

Side effects:
- Drops the per-tenant chroma collection and recreates it (because dim may
  have changed).
- Does NOT touch the Context Graph (entities are unchanged).
- Does NOT touch DiaryStore (text + image_description preserved).

Usage:
    cd backend && python -m scripts.reembed
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from echo.agents.memory import _chunk_if_long, _compose_embed_text  # noqa: E402
from echo.config import settings  # noqa: E402
from echo.core import setup_logging  # noqa: E402
from echo.core.schemas import MemoryChunk  # noqa: E402
from echo.memory import get_diary_store, get_vector_store  # noqa: E402
from echo.tools import get_embedder  # noqa: E402


def main() -> None:
    setup_logging()

    user_id = settings.default_user_id
    pet_id = settings.default_pet_id

    diary_store = get_diary_store()
    entries = diary_store.list_all(user_id, pet_id)
    if not entries:
        print(f"[reembed] no diaries found for {user_id}/{pet_id}")
        sys.exit(0)
    print(f"[reembed] found {len(entries)} diaries; re-embedding…")

    # Drop & re-create the chroma collection so dim mismatches don't hurt us.
    vstore = get_vector_store()
    coll_name = f"echo_{user_id}_{pet_id}"
    try:
        vstore._client.delete_collection(coll_name)  # type: ignore[attr-defined]
        print(f"[reembed] dropped old collection {coll_name}")
    except Exception as e:
        print(f"[reembed] could not drop collection (probably absent): {e}")

    # Build all chunks (re-using the same compose+chunk helpers as ingest)
    all_chunks: list[MemoryChunk] = []
    all_texts: list[str] = []
    for entry in entries:
        embed_text = _compose_embed_text(entry)
        for cid, text in _chunk_if_long(entry.diary_id, embed_text):
            chunk = MemoryChunk(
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
            all_chunks.append(chunk)
            all_texts.append(text)

    print(f"[reembed] {len(all_chunks)} chunks → calling embedder…")
    embedder = get_embedder()
    print(f"[reembed] embedder dim = {embedder.dim}")
    embeddings = embedder.embed(all_texts)
    print(f"[reembed] got {len(embeddings)} embeddings; upserting to chroma…")
    vstore.upsert(all_chunks, embeddings)
    print(f"[reembed] DONE — {len(all_chunks)} chunks re-embedded into {coll_name}")


if __name__ == "__main__":
    main()
