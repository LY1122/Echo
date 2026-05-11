"""Generation Agent — Plan-and-Execute pattern for the daily memory card.

Steps:
  1. Plan: pick a retrieval angle for today
     (e.g. "anniversary" / "weather match" / "favorite-place memory")
  2. Execute: call Retrieval Agent
  3. Compose: assemble prompt with profile + retrieved chunks +
     grounding whitelist (from Context Graph) + weather/date context
  4. Generate narrative; verify entities against whitelist
  5. Pick a Maggie avatar by weather x time-of-day

Design rationale:
- Grounding whitelist is what prevents hallucinated places/activities.
- We include `referenced_diary_ids` so the UI can let the user click back to
  the source diaries (audit trail).
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

from ..config import settings
from ..core import get_logger
from ..core.schemas import MemoryNarrative
from ..memory import get_graph_store, get_profile_store
from ..tools import get_llm, today_weather

from .retrieval import retrieve

logger = get_logger(__name__)


# ---- Plan step ----

PLAN_SYSTEM = (
    "You decide what kind of memory to surface today for a grieving pet owner. "
    "Be tasteful and varied — sometimes a happy moment, sometimes a quiet one."
)
PLAN_USER_TEMPLATE = """今天是 {today}（距离 {pet_name} 离开已 {days_since_loss} 天）。
天气：{weather}

请为今天选一种回忆角度，并给出对应的检索查询。仅输出严格 JSON：
{{
  "angle": "<happy_moment|quiet_companion|favorite_place|special_day|recovery|farewell>",
  "retrieval_query": "<用一句话生成 RAG 检索查询，2-15 字>"
}}"""


def plan_today(pet_name: str, today: date, days_since_loss: int, weather_summary: str) -> dict:
    raw = get_llm().complete(
        system=PLAN_SYSTEM,
        user=PLAN_USER_TEMPLATE.format(
            today=today.isoformat(),
            pet_name=pet_name,
            days_since_loss=days_since_loss,
            weather=weather_summary,
        ),
        max_tokens=200,
        temperature=0.6,
        json_mode=True,
    )
    from ..tools import safe_json_parse

    parsed = safe_json_parse(raw)
    if isinstance(parsed, dict) and parsed.get("retrieval_query"):
        return parsed
    return {"angle": "quiet_companion", "retrieval_query": f"{pet_name} 平凡的一天"}


# ---- Compose + generate ----

GEN_SYSTEM = (
    "你是一位温暖、克制、私密的记忆陪伴助手，为失去宠物的主人写一段 100-180 字的 "
    "回忆叙事。绝不使用陈词滥调（'彩虹桥'、'安息'、'天堂'之类），不煽情，不评价主人的情绪。"
)

GEN_USER_TEMPLATE = """【宠物档案】
{profile_json}

【今天的语境】
- 日期: {today}
- 距离 {pet_name} 离开: {days_since_loss} 天
- 天气: {weather}
- 时段: {time_of_day}
- 选择的回忆角度: {angle}

【grounding 白名单（只允许使用这些实体）】
- 地点: {whitelist_places}
- 活动: {whitelist_activities}
- 人物: {whitelist_people}

【从主人日记中检索到的相关片段】
{retrieved_chunks}

【写作要求】
- 用第二人称（"你"指主人）
- 自然引用一个具体的日记细节（具体的某一天、某一动作、某一物品）
- 段尾留一个开放问题或一个想象画面，邀请主人回应
- 100-180 字
- 仅输出叙事正文，不要任何前缀/解释"""


def _format_chunks_for_prompt(retrieval_result: dict) -> str:
    final = retrieval_result.get("final", [])
    if not final:
        return "（暂无相关日记）"
    lines = []
    for c in final:
        date_str = (c.get("metadata") or {}).get("date", "")
        diary_id = c.get("diary_id", "")
        text = c.get("text", "").strip()
        lines.append(f"- ({date_str}, {diary_id}) {text[:300]}")
    return "\n".join(lines)


def _pick_avatar(weather_summary: str, time_of_day: str) -> str | None:
    """Match weather x time → preferred avatar filename. Falls back to any
    available avatar if the preferred one is missing."""
    asset_dir = Path("data/assets/maggie_avatars")
    preferred_map = {
        ("sunny", "day"): "park_day.jpg",
        ("cloudy", "day"): "lawn_day.jpg",
        ("light rain", "day"): "bedroom_day.jpg",
        ("foggy", "day"): "park_dawn.jpg",
        ("windy", "day"): "lawn_day.jpg",
        ("sunny", "evening"): "park_dusk.jpg",
        ("light rain", "night"): "bedroom_night.jpg",
    }
    preferred = preferred_map.get((weather_summary, time_of_day))
    if preferred:
        candidate = asset_dir / preferred
        if candidate.exists():
            return str(candidate)
    if asset_dir.exists():
        any_jpg = next(asset_dir.glob("*.jpg"), None)
        if any_jpg:
            return str(any_jpg)
    return None


def _entities_in_text(text: str, whitelist: dict[str, list[str]]) -> list[str]:
    found = []
    for items in whitelist.values():
        for item in items:
            if item and item in text:
                found.append(item)
    return found


def generate_today(user_id: str, pet_id: str, today: date | None = None) -> MemoryNarrative:
    today = today or date.today()
    profile = get_profile_store().get(user_id, pet_id)
    if not profile:
        raise ValueError(f"No profile for {user_id}/{pet_id}")
    pet_name = profile.name
    weather = today_weather(today)

    days_since_loss = 0
    if profile.passed_away:
        try:
            d = datetime.fromisoformat(profile.passed_away).date()
            days_since_loss = (today - d).days
        except Exception:
            pass

    # 1. Plan
    plan = plan_today(pet_name, today, days_since_loss, weather["summary"])
    logger.info("generation_plan", **plan)

    # 2. Execute (retrieve)
    retrieval = retrieve(plan["retrieval_query"], user_id, pet_id, top_k_final=3)

    # 3. Compose grounding whitelist
    graph = get_graph_store()
    whitelist = graph.grounding_whitelist(user_id, pet_id)

    # 4. Generate
    user_prompt = GEN_USER_TEMPLATE.format(
        profile_json=profile.model_dump_json(),
        today=today.isoformat(),
        pet_name=pet_name,
        days_since_loss=days_since_loss,
        weather=f"{weather['summary']}, {weather['temperature_c']}°C ({weather['feeling']})",
        time_of_day=weather["day_or_night"],
        angle=plan.get("angle", "quiet_companion"),
        whitelist_places=", ".join(whitelist.get("Place", [])) or "（暂无）",
        whitelist_activities=", ".join(whitelist.get("Activity", [])) or "（暂无）",
        whitelist_people=", ".join(whitelist.get("Person", [])) or "（暂无）",
        retrieved_chunks=_format_chunks_for_prompt(retrieval),
    )
    narrative_text = get_llm().complete(
        system=GEN_SYSTEM, user=user_prompt, max_tokens=600, temperature=0.7,
    ).strip()

    grounding_entities = _entities_in_text(narrative_text, whitelist)

    referenced = list({c.get("diary_id") for c in retrieval.get("final", []) if c.get("diary_id")})

    return MemoryNarrative(
        user_id=user_id,
        pet_id=pet_id,
        narrative=narrative_text,
        referenced_diary_ids=referenced,
        grounding_entities=grounding_entities,
        avatar_image=_pick_avatar(weather["summary"], weather["day_or_night"]),
        context={
            "date": today.isoformat(),
            "days_since_loss": days_since_loss,
            "weather": weather,
            "plan": plan,
            "retrieval_summary": {
                "sub_queries": retrieval.get("sub_queries", []),
                "n_vector_candidates": len(retrieval.get("vector_candidates", [])),
                "n_final": len(retrieval.get("final", [])),
            },
        },
    )
