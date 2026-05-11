"""Vision tool — describes a pet photo into structured JSON for ingestion.

Gracefully skips when the image file is missing (1-day MVP often runs without
real photos; system stays end-to-end functional with text-only diaries).
"""
from __future__ import annotations

from pathlib import Path

from ..core import get_logger
from .llm import get_vision, safe_json_parse

logger = get_logger(__name__)


VISION_SYSTEM = (
    "You are a careful image describer for a pet memorial assistant. "
    "Look at the photo and produce structured JSON describing the pet, scene, "
    "and visible details. Be specific and grounded — do not invent details."
)

VISION_USER = """Describe this pet photo for memorial ingestion. Return STRICT JSON only:
{
  "scene": "<one-sentence visual setting, e.g. 'wet sand beach at sunset'>",
  "pet_action": "<what the pet appears to be doing>",
  "objects": ["<visible objects, e.g. 'frisbee', 'driftwood'>"],
  "mood": "<one of: joyful, calm, playful, curious, tired, sad, contemplative>",
  "colors": ["<dominant colors>"],
  "time_of_day": "<morning|day|evening|night|unclear>"
}
No prose. JSON only."""


def describe_image_or_skip(image_path: str | None) -> dict | None:
    """Returns structured description, or None if image cannot be processed.

    Production layer wraps this with circuit breaker + S3 presigned URL handling.
    """
    if not image_path:
        return None
    p = Path(image_path)
    if not p.exists():
        logger.info("vision_skipped_missing_file", path=image_path)
        return None
    try:
        vision = get_vision()
        raw = vision.vision(
            system=VISION_SYSTEM,
            user=VISION_USER,
            image_path=image_path,
            max_tokens=512,
            temperature=0.2,
            json_mode=True,
        )
        parsed = safe_json_parse(raw)
        if isinstance(parsed, dict):
            logger.info("vision_described", path=image_path, keys=list(parsed.keys()))
            return parsed
        return None
    except Exception as e:  # graceful degradation
        logger.warning("vision_failed_softly", path=image_path, error=str(e))
        return None


def description_to_text(desc: dict | None) -> str:
    """Render the structured description back into a sentence for embedding."""
    if not desc:
        return ""
    parts = []
    if desc.get("scene"):
        parts.append(f"场景: {desc['scene']}")
    if desc.get("pet_action"):
        parts.append(f"宠物动作: {desc['pet_action']}")
    if desc.get("objects"):
        parts.append(f"可见物品: {', '.join(desc['objects'])}")
    if desc.get("mood"):
        parts.append(f"情绪: {desc['mood']}")
    if desc.get("time_of_day"):
        parts.append(f"时段: {desc['time_of_day']}")
    return "[图片描述] " + "；".join(parts)
