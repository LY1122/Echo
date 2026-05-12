"""Vision tool — describes a pet photo into structured JSON for ingestion.

Gracefully skips when the image file is missing (1-day MVP often runs without
real photos; system stays end-to-end functional with text-only diaries).
"""
from __future__ import annotations

from pathlib import Path

from ..config import settings
from ..core import get_logger
from .llm import get_vision, safe_json_parse

logger = get_logger(__name__)


def resolve_photo_path(image_path: str | None) -> Path | None:
    """Resolve a photo path against the seed photos directory.

    Accepts:
      - absolute paths (used as-is)
      - bare filenames like 'diary_001.jpg' → resolved under seed/photos/
      - relative paths like 'photos/diary_001.jpg' → resolved under seed/
    """
    if not image_path:
        return None
    p = Path(image_path)
    if p.is_absolute() and p.exists():
        return p
    # Try seed/photos/<name>
    candidate = settings.seed_path / "photos" / p.name
    if candidate.exists():
        return candidate
    # Try seed/<relative>
    candidate2 = settings.seed_path / image_path
    if candidate2.exists():
        return candidate2
    # Try uploads/<name> (for runtime-posted diaries via /api/diary)
    uploads = settings.seed_path.parent / "uploads" / p.name
    if uploads.exists():
        return uploads
    return None


VISION_SYSTEM = (
    "You are a careful image describer for a pet memorial assistant. "
    "Look at the photo and produce structured JSON describing the pet, scene, "
    "and visible details. Be specific and grounded — do not invent details. "
    "IMPORTANT: All free-text values (scene, pet_action, objects, mood) must be "
    "written in 中文 (Chinese), because they will be embedded alongside Chinese "
    "diary text. Concrete nouns must use the Chinese word (e.g. 西瓜, 草莓, "
    "沙发, 地毯). Time-of-day uses the literal English enum value."
)

VISION_USER = """Describe this pet photo for memorial ingestion. Return STRICT JSON only:
{
  "scene": "<一句话描述场景, e.g. '夕阳下的湿沙滩'>",
  "pet_action": "<宠物在做什么>",
  "objects": ["<中文写出可见物品, e.g. '西瓜', '草莓', '盘子'>"],
  "mood": "<one of: 开心/平静/俏皮/好奇/疲倦/伤感/沉思>",
  "colors": ["<主要颜色>"],
  "time_of_day": "<morning|day|evening|night|unclear>"
}
No prose. JSON only. All free-text in 中文."""


def describe_image_or_skip(image_path: str | None) -> dict | None:
    """Returns structured description, or None if image cannot be processed.

    Production layer wraps this with circuit breaker + S3 presigned URL handling.
    """
    if not image_path:
        return None
    resolved = resolve_photo_path(image_path)
    if resolved is None:
        logger.info("vision_skipped_missing_file", path=image_path)
        return None
    try:
        vision = get_vision()
        raw = vision.vision(
            system=VISION_SYSTEM,
            user=VISION_USER,
            image_path=str(resolved),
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
