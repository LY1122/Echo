"""ChromaDB adapter implementing VectorStore.

Collection naming: `echo_<user_id>_<pet_id>` so multi-tenant data is partitioned
from day 1. Production drop-in: write `PgVectorStore(VectorStore)` with the same
interface; nothing else changes.
"""
from __future__ import annotations

from typing import Sequence

import chromadb
from chromadb.config import Settings as ChromaSettings

from ..config import settings
from ..core import get_logger
from ..core.interfaces import VectorStore
from ..core.schemas import MemoryChunk, RetrievedChunk

logger = get_logger(__name__)


def _collection_name(user_id: str, pet_id: str) -> str:
    return f"echo_{user_id}_{pet_id}"


class ChromaVectorStore(VectorStore):
    def __init__(self, persist_path: str | None = None) -> None:
        path = persist_path or str(settings.chroma_path)
        self._client = chromadb.PersistentClient(
            path=path,
            settings=ChromaSettings(anonymized_telemetry=False, allow_reset=True),
        )
        logger.info("chroma_initialized", path=path)

    def _coll(self, user_id: str, pet_id: str):
        return self._client.get_or_create_collection(
            name=_collection_name(user_id, pet_id),
            metadata={"user_id": user_id, "pet_id": pet_id},
        )

    def upsert(
        self,
        chunks: Sequence[MemoryChunk],
        embeddings: Sequence[Sequence[float]],
    ) -> None:
        if not chunks:
            return
        # Group by tenant to write in one call per collection
        by_coll: dict[tuple[str, str], list[tuple[MemoryChunk, Sequence[float]]]] = {}
        for c, e in zip(chunks, embeddings, strict=True):
            by_coll.setdefault((c.user_id, c.pet_id), []).append((c, e))

        for (user_id, pet_id), items in by_coll.items():
            coll = self._coll(user_id, pet_id)
            ids, docs, metas, embs = [], [], [], []
            for c, e in items:
                ids.append(c.chunk_id)
                docs.append(c.text)
                # Chroma metadata only accepts str/int/float/bool; flatten lists
                meta = {"diary_id": c.diary_id, "user_id": c.user_id, "pet_id": c.pet_id}
                for k, v in c.metadata.items():
                    if isinstance(v, (str, int, float, bool)):
                        meta[k] = v
                    elif isinstance(v, list):
                        meta[k] = ", ".join(str(x) for x in v)
                metas.append(meta)
                embs.append(list(e))
            coll.upsert(ids=ids, documents=docs, metadatas=metas, embeddings=embs)
            logger.info("chroma_upserted", count=len(ids), user_id=user_id, pet_id=pet_id)

    def query(
        self,
        embedding: Sequence[float],
        user_id: str,
        pet_id: str,
        top_k: int = 10,
        where: dict | None = None,
    ) -> list[RetrievedChunk]:
        coll = self._coll(user_id, pet_id)
        existing = coll.count()
        if existing == 0:
            return []
        results = coll.query(
            query_embeddings=[list(embedding)],
            n_results=min(top_k, existing),
            where=where,
        )
        out: list[RetrievedChunk] = []
        ids_raw = results.get("ids") or [[]]
        docs_raw = results.get("documents") or [[]]
        metas_raw = results.get("metadatas") or [[]]
        dists_raw = results.get("distances") or [[]]
        ids = ids_raw[0] if ids_raw else []
        docs = docs_raw[0] if docs_raw else []
        metas = metas_raw[0] if metas_raw else []
        dists = dists_raw[0] if dists_raw else []
        for i, doc, meta, dist in zip(ids, docs, metas, dists, strict=False):
            # Chroma can return None metadata when a record was upserted with
            # `metadatas=None`; treat it as an empty dict so downstream code
            # doesn't choke.
            meta = meta or {}
            # cosine distance → similarity 1 - d (Chroma uses L2 by default; we'll
            # treat as a generic descending-relevance score = -distance)
            out.append(
                RetrievedChunk(
                    chunk_id=i,
                    diary_id=meta.get("diary_id", i),
                    text=doc,
                    score=float(1.0 - (dist or 0.0)),
                    metadata=dict(meta),
                )
            )
        return out

    def delete_user(self, user_id: str) -> None:
        for coll in self._client.list_collections():
            if coll.name.startswith(f"echo_{user_id}_"):
                self._client.delete_collection(coll.name)
                logger.info("chroma_deleted_collection", collection=coll.name)

    def count(self, user_id: str, pet_id: str) -> int:
        try:
            return self._coll(user_id, pet_id).count()
        except Exception:
            return 0


_singleton: ChromaVectorStore | None = None


def get_vector_store() -> VectorStore:
    global _singleton
    if _singleton is None:
        _singleton = ChromaVectorStore()
    return _singleton
