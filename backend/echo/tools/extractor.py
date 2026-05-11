"""Entity / relation extractor.

Reads a diary entry → returns lists of places/activities/emotions/people +
(entity, relation, entity) triples for the Context Graph.

Uses the configured LLM provider; falls back to empty output on failure so the
ingest pipeline never crashes.
"""
from __future__ import annotations

from ..core import get_logger
from .llm import get_llm, safe_json_parse

logger = get_logger(__name__)


EXTRACT_SYSTEM = (
    "You are a careful information extractor for a pet memorial app. "
    "Read the user's diary entry about their pet and extract grounded entities. "
    "Do not invent. If something is not in the text, leave it empty."
)

EXTRACT_USER_TEMPLATE = """以下是关于宠物 {pet_name} 的一篇日记。请抽取出现在文字中的实体，输出严格 JSON：

【日记】
{diary_text}

【输出格式】
{{
  "places": ["..."],
  "activities": ["..."],
  "emotions": ["..."],
  "people": ["..."],
  "objects": ["..."],
  "triples": [
    {{"src": "{pet_name}", "rel": "MENTIONS_PLACE|MENTIONS_ACTIVITY|MENTIONS_EMOTION|MENTIONS_PERSON", "dst": "..."}}
  ]
}}

要求：
- places/activities/emotions/people 用中文短语，每条尽量短（1-4 字）
- 只抽取确实出现在文字中的实体
- triples 数量 3-8 条
- 严格 JSON，无任何解释文字"""


DEFAULT_OUT = {
    "places": [],
    "activities": [],
    "emotions": [],
    "people": [],
    "objects": [],
    "triples": [],
}


def extract_entities(diary_text: str, pet_name: str) -> dict:
    try:
        llm = get_llm()
        raw = llm.complete(
            system=EXTRACT_SYSTEM,
            user=EXTRACT_USER_TEMPLATE.format(diary_text=diary_text, pet_name=pet_name),
            max_tokens=800,
            temperature=0.1,
            json_mode=True,
        )
        parsed = safe_json_parse(raw)
        if not isinstance(parsed, dict):
            return DEFAULT_OUT.copy()
        # ensure all keys present
        out = DEFAULT_OUT.copy()
        out.update({k: parsed.get(k, v) for k, v in DEFAULT_OUT.items()})
        logger.info(
            "extracted_entities",
            places=len(out["places"]),
            activities=len(out["activities"]),
            emotions=len(out["emotions"]),
            people=len(out["people"]),
            triples=len(out["triples"]),
        )
        return out
    except Exception as e:
        logger.warning("extract_failed_softly", error=str(e))
        return DEFAULT_OUT.copy()
