"""LLM provider adapters.

Implements `LLMProvider` for Anthropic Claude and Google Gemini behind a uniform
interface. All upstream agents call `get_llm()` and never know which vendor.

Why this matters in 1-day version: degradation. If Claude rate-limits, we flip
ECHO_LLM_PROVIDER=google and retry without code change.
"""
from __future__ import annotations

import base64
import json
import re

# ---- Image format detection (used by both Anthropic + Google vision adapters) ----

_IMAGE_MAGIC_BYTES: list[tuple[bytes, str]] = [
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"RIFF", "image/webp"),  # WEBP starts with RIFF then has WEBP at offset 8; good-enough
]


def _detect_image_media_type(raw: bytes, fallback_suffix: str = "") -> str:
    """Detect the real image format from magic bytes.

    Why: filename suffixes lie (a `.jpg` file can be a PNG after a rename).
    Anthropic / Google vision APIs reject the call if media_type doesn't match
    the actual bytes — leading to opaque `BadRequestError`. This makes vision
    robust to any rename / extension drift.
    """
    for sig, mime in _IMAGE_MAGIC_BYTES:
        if raw.startswith(sig):
            return mime
    # Fallback to suffix-based guess if magic detection failed
    suf = fallback_suffix.lower()
    if suf in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if suf == ".png":
        return "image/png"
    if suf == ".webp":
        return "image/webp"
    if suf == ".gif":
        return "image/gif"
    return "application/octet-stream"
from pathlib import Path

from tenacity import retry, stop_after_attempt, wait_exponential

from ..config import settings
from ..core import get_logger
from ..core.interfaces import LLMProvider

logger = get_logger(__name__)


def _strip_json(text: str) -> str:
    """LLMs love wrapping JSON in ```json ... ``` fences. Strip them."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


# ---------------- Anthropic ----------------


class AnthropicLLM(LLMProvider):
    def __init__(self, model: str, api_key: str | None) -> None:
        try:
            import anthropic
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("anthropic package missing; pip install anthropic") from e
        self._client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
        self._model = model

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    def complete(
        self,
        system: str,
        user: str,
        *,
        max_tokens: int = 1024,
        temperature: float = 0.7,
        json_mode: bool = False,
    ) -> str:
        msg = self._client.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        text = msg.content[0].text  # type: ignore[union-attr]
        if json_mode:
            text = _strip_json(text)
        return text

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    def vision(
        self,
        system: str,
        user: str,
        image_path: str,
        *,
        max_tokens: int = 1024,
        temperature: float = 0.3,
        json_mode: bool = False,
    ) -> str:
        path = Path(image_path)
        if not path.exists():
            raise FileNotFoundError(f"Vision input not found: {image_path}")
        raw = path.read_bytes()
        media_type = _detect_image_media_type(raw, fallback_suffix=path.suffix)
        b64 = base64.standard_b64encode(raw).decode()

        msg = self._client.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {"type": "base64", "media_type": media_type, "data": b64},
                        },
                        {"type": "text", "text": user},
                    ],
                }
            ],
        )
        text = msg.content[0].text  # type: ignore[union-attr]
        if json_mode:
            text = _strip_json(text)
        return text


# ---------------- Google Gemini ----------------


class GeminiLLM(LLMProvider):
    def __init__(self, model: str, api_key: str | None) -> None:
        try:
            import google.generativeai as genai
        except ImportError as e:  # pragma: no cover
            raise RuntimeError(
                "google-generativeai missing; pip install google-generativeai"
            ) from e
        if api_key:
            genai.configure(api_key=api_key)
        self._genai = genai
        self._model = model

    def _make_model(self, system: str):
        return self._genai.GenerativeModel(model_name=self._model, system_instruction=system)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    def complete(
        self,
        system: str,
        user: str,
        *,
        max_tokens: int = 1024,
        temperature: float = 0.7,
        json_mode: bool = False,
    ) -> str:
        model = self._make_model(system)
        cfg = self._genai.types.GenerationConfig(
            temperature=temperature, max_output_tokens=max_tokens
        )
        resp = model.generate_content(user, generation_config=cfg)
        text = resp.text or ""
        if json_mode:
            text = _strip_json(text)
        return text

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    def vision(
        self,
        system: str,
        user: str,
        image_path: str,
        *,
        max_tokens: int = 1024,
        temperature: float = 0.3,
        json_mode: bool = False,
    ) -> str:
        from PIL import Image

        path = Path(image_path)
        if not path.exists():
            raise FileNotFoundError(f"Vision input not found: {image_path}")
        img = Image.open(path)
        model = self._make_model(system)
        cfg = self._genai.types.GenerationConfig(
            temperature=temperature, max_output_tokens=max_tokens
        )
        resp = model.generate_content([user, img], generation_config=cfg)
        text = resp.text or ""
        if json_mode:
            text = _strip_json(text)
        return text


# ---------------- Factory ----------------


_llm_singleton: LLMProvider | None = None
_vision_singleton: LLMProvider | None = None


def get_llm() -> LLMProvider:
    global _llm_singleton
    if _llm_singleton is None:
        provider = settings.llm_provider.lower()
        if provider == "anthropic":
            _llm_singleton = AnthropicLLM(settings.llm_model, settings.anthropic_api_key)
        elif provider == "google":
            _llm_singleton = GeminiLLM(settings.llm_model, settings.google_api_key)
        else:
            raise ValueError(f"Unknown LLM provider: {provider}")
        logger.info("llm_provider_initialized", provider=provider, model=settings.llm_model)
    return _llm_singleton


def get_vision() -> LLMProvider:
    global _vision_singleton
    if _vision_singleton is None:
        provider = settings.vision_provider.lower()
        if provider == "anthropic":
            _vision_singleton = AnthropicLLM(settings.vision_model, settings.anthropic_api_key)
        elif provider == "google":
            _vision_singleton = GeminiLLM(settings.vision_model, settings.google_api_key)
        else:
            raise ValueError(f"Unknown vision provider: {provider}")
        logger.info(
            "vision_provider_initialized", provider=provider, model=settings.vision_model
        )
    return _vision_singleton


def safe_json_parse(raw: str) -> dict | list:
    """Robust JSON parsing for LLM outputs."""
    raw = _strip_json(raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # try grabbing first {...} or [...]
        match = re.search(r"(\[.*\]|\{.*\})", raw, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise
