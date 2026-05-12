"""Retrieval Agent — ReAct-style RAG with reranking and poisoning sanity check.

Flow:
  1. Query rewriting (1-3 sub-queries via LLM) — improves recall
  2. Vector search (ChromaDB) → top-K (default 10) per sub-query, merged
  3. Re-ranking (Claude-as-reranker; lighter than Cohere, no extra dep)
  4. Context-poisoning check: ask LLM to flag chunks that contradict the pet
     profile (de-weight or drop them)

Returns top-N with explanations (which is great for the demo log).
"""
from __future__ import annotations

from ..core import get_logger
from ..core.schemas import RetrievedChunk
from ..memory import get_profile_store, get_vector_store
from ..tools import get_embedder, get_llm, safe_json_parse

logger = get_logger(__name__)


# ---- Query rewrite ----

REWRITE_SYSTEM = (
    "You rewrite user questions into 1-3 retrieval-friendly sub-queries for a "
    "pet-memorial vector store. Keep them short, in the same language."
)
REWRITE_USER = """用户问题:
{query}

请输出 1-3 条改写的检索查询（用于向量库召回相关日记），仅输出严格 JSON：
{{"queries": ["...", "..."]}}"""


def rewrite_query(query: str) -> list[str]:
    try:
        raw = get_llm().complete(
            system=REWRITE_SYSTEM,
            user=REWRITE_USER.format(query=query),
            max_tokens=200,
            temperature=0.2,
            json_mode=True,
        )
        data = safe_json_parse(raw)
        if isinstance(data, dict) and isinstance(data.get("queries"), list):
            qs = [q for q in data["queries"] if isinstance(q, str) and q.strip()]
            if qs:
                return qs[:3]
    except Exception as e:
        logger.warning("rewrite_failed_softly", error=str(e))
    return [query]


# ---- Reranker (Claude-as-judge; replaces Cohere for the 1-day MVP) ----

RERANK_SYSTEM = (
    "You are a strict reranker. Given a query and N candidate diary excerpts, "
    "rank them by how directly they answer the query. Output JSON only."
)
RERANK_USER_TEMPLATE = """查询：{query}

候选条目（编号 1..{n}）：
{candidates}

请输出 JSON：
{{
  "ranking": [<最相关的索引>, ...],   // 长度 {n}，全部覆盖一次
  "reasons": {{"<index>": "<一句解释>"}}
}}
仅输出 JSON。"""


def llm_rerank(query: str, candidates: list[RetrievedChunk]) -> list[RetrievedChunk]:
    if len(candidates) <= 1:
        return candidates
    body = "\n\n".join(
        f"[{i + 1}] (date={c.metadata.get('date', '')}) {c.text[:300]}"
        for i, c in enumerate(candidates)
    )
    try:
        raw = get_llm().complete(
            system=RERANK_SYSTEM,
            user=RERANK_USER_TEMPLATE.format(query=query, n=len(candidates), candidates=body),
            max_tokens=500,
            temperature=0.0,
            json_mode=True,
        )
        data = safe_json_parse(raw)
        if isinstance(data, dict) and isinstance(data.get("ranking"), list):
            order = [int(i) - 1 for i in data["ranking"] if isinstance(i, (int, str))]
            order = [i for i in order if 0 <= i < len(candidates)]
            seen = set()
            ranked: list[RetrievedChunk] = []
            for i in order:
                if i in seen:
                    continue
                seen.add(i)
                c = candidates[i].model_copy()
                # boost the score so downstream sees a clear order from the rerank
                c.score = 1.0 - (len(ranked) / max(len(candidates), 1))
                reason = (data.get("reasons") or {}).get(str(i + 1))
                if reason:
                    c.metadata = {**c.metadata, "rerank_reason": reason}
                ranked.append(c)
            # add any missed candidates at the end
            for i, c in enumerate(candidates):
                if i not in seen:
                    ranked.append(c)
            return ranked
    except Exception as e:
        logger.warning("rerank_failed_softly", error=str(e))
    return candidates


# ---- Context poisoning sanity check ----

POISON_SYSTEM = (
    "You evaluate whether candidate chunks are consistent with the pet's known "
    "profile. Flag ANY chunk that mentions a place/activity/person not present "
    "in the profile or extracted entities — those are likely poisoning."
)
POISON_USER_TEMPLATE = """宠物档案 (profile)：
{profile_json}

候选条目：
{candidates}

请输出严格 JSON，结构必须是一个对象：
{{"flags": [<index from 1>, ...], "reason": "..."}}

要求：
- 如果没有任何可疑条目，输出 {{"flags": [], "reason": ""}}
- 不要输出数组、字符串或其它非对象的内容
- 不要在 JSON 前后加任何解释或 markdown 代码块"""


def poison_check(
    user_id: str, pet_id: str, candidates: list[RetrievedChunk]
) -> list[RetrievedChunk]:
    if not candidates:
        return candidates
    profile = get_profile_store().get(user_id, pet_id)
    if not profile:
        return candidates
    body = "\n\n".join(f"[{i + 1}] {c.text[:280]}" for i, c in enumerate(candidates))
    try:
        raw = get_llm().complete(
            system=POISON_SYSTEM,
            user=POISON_USER_TEMPLATE.format(
                profile_json=profile.model_dump_json(),
                candidates=body,
            ),
            max_tokens=300,
            temperature=0.0,
            json_mode=True,
        )
        data = safe_json_parse(raw)
        if isinstance(data, dict):
            flags = {int(i) - 1 for i in (data.get("flags") or []) if isinstance(i, (int, str))}
            for i in flags:
                if 0 <= i < len(candidates):
                    candidates[i].metadata = {
                        **candidates[i].metadata,
                        "poison_flag": True,
                        "poison_reason": data.get("reason", ""),
                    }
                    candidates[i].score *= 0.3  # de-weight, do not drop entirely
    except Exception as e:
        logger.warning("poison_check_failed_softly", error=str(e))
    return candidates


# ---- Public entry point ----


def retrieve(
    query: str,
    user_id: str,
    pet_id: str,
    top_k_vector: int = 10,
    top_k_final: int = 3,
    enable_poison_check: bool = True,
) -> dict:
    """Retrieval Agent main loop.

    Returns a dict so the demo can render every intermediate step.
    """
    log = logger.bind(query=query, user_id=user_id, pet_id=pet_id)

    # Step 1: rewrite
    sub_queries = rewrite_query(query)
    log.info("rewritten", sub_queries=sub_queries)

    # Step 2: vector search per sub-query, merge
    embedder = get_embedder()
    embeddings = embedder.embed(sub_queries)
    vector_store = get_vector_store()
    seen_ids: set[str] = set()
    merged: list[RetrievedChunk] = []
    for sq, emb in zip(sub_queries, embeddings, strict=True):
        hits = vector_store.query(emb, user_id, pet_id, top_k=top_k_vector)
        for h in hits:
            if h.chunk_id in seen_ids:
                continue
            seen_ids.add(h.chunk_id)
            merged.append(h)
    log.info("vector_search_done", n_candidates=len(merged))

    if not merged:
        return {
            "query": query,
            "sub_queries": sub_queries,
            "vector_candidates": [],
            "reranked": [],
            "final": [],
        }

    # truncate to keep rerank prompt manageable
    merged = sorted(merged, key=lambda c: -c.score)[: top_k_vector + 2]

    # Step 3: rerank
    reranked = llm_rerank(query, merged)

    # Step 4: poison check
    if enable_poison_check:
        reranked = poison_check(user_id, pet_id, reranked)

    final = sorted(reranked, key=lambda c: -c.score)[:top_k_final]
    log.info("retrieval_done", n_final=len(final))
    return {
        "query": query,
        "sub_queries": sub_queries,
        "vector_candidates": [c.model_dump() for c in merged],
        "reranked": [c.model_dump() for c in reranked],
        "final": [c.model_dump() for c in final],
    }
