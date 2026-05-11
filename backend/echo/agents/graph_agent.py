"""Graph Agent — multi-hop traversal + LLM summarization over the Context Graph.

Two main entry points:
- `subgraph_for(label)` — returns the subgraph centered on a place/activity/etc.
- `summarize_subgraph(label)` — returns natural-language summary using the
  diaries connected to that node.

Used by:
- the frontend "Timeline" tab (renders pyvis HTML for whole graph)
- the API `/graph/node/{label}` for click-to-explore
"""
from __future__ import annotations

from pathlib import Path

from ..core import get_logger
from ..memory import get_diary_store, get_graph_store
from ..tools import get_llm

logger = get_logger(__name__)


def export_full_graph_html(user_id: str, pet_id: str, output_path: str | Path) -> str:
    output_path = str(output_path)
    return get_graph_store().export_html(user_id, pet_id, output_path)


def diaries_for_label(user_id: str, pet_id: str, label: str) -> list[dict]:
    """Return all diary entries that mention a given place/activity/emotion/person."""
    graph = get_graph_store()
    diary_ids = graph.diaries_mentioning(user_id, pet_id, label)
    diary_store = get_diary_store()
    out: list[dict] = []
    for did in diary_ids:
        entry = diary_store.get(user_id, pet_id, did)
        if entry:
            out.append(entry.model_dump(mode="json"))
    return out


SUMMARIZE_SYSTEM = (
    "You synthesize a short narrative summary of a pet's repeated experiences "
    "with a particular place/activity/person, grounded only in the diaries given."
)
SUMMARIZE_USER = """该宠物与「{label}」相关的日记如下（共 {n} 条）：

{entries}

请用 80-150 字总结这些片段中的共同情绪和细节。仅输出正文。"""


def summarize_label(user_id: str, pet_id: str, label: str) -> dict:
    entries = diaries_for_label(user_id, pet_id, label)
    if not entries:
        return {"label": label, "n": 0, "summary": "暂无相关记忆。", "diaries": []}
    body = "\n\n".join(f"- ({e['date']}) {e['text'][:200]}" for e in entries)
    try:
        text = get_llm().complete(
            system=SUMMARIZE_SYSTEM,
            user=SUMMARIZE_USER.format(label=label, n=len(entries), entries=body),
            max_tokens=400,
            temperature=0.5,
        ).strip()
    except Exception as e:
        logger.warning("summarize_failed_softly", error=str(e))
        text = f"找到 {len(entries)} 条与「{label}」相关的日记。"
    return {"label": label, "n": len(entries), "summary": text, "diaries": entries}
