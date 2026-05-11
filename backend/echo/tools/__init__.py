"""Tool layer — thin wrappers around external services, behind core/ interfaces."""
from .embed import get_embedder
from .extractor import extract_entities
from .llm import get_llm, get_vision, safe_json_parse
from .vision import describe_image_or_skip, description_to_text
from .weather import today_weather

__all__ = [
    "describe_image_or_skip",
    "description_to_text",
    "extract_entities",
    "get_embedder",
    "get_llm",
    "get_vision",
    "safe_json_parse",
    "today_weather",
]
