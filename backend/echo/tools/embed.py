"""Embedding provider — OpenAI text-embedding-3-small for MVP."""
from __future__ import annotations

from typing import Sequence

from tenacity import retry, stop_after_attempt, wait_exponential

from ..config import settings
from ..core import get_logger
from ..core.interfaces import EmbeddingProvider

logger = get_logger(__name__)

_EMBED_DIMS = {
    "text-embedding-3-small": 1536,
    "text-embedding-3-large": 3072,
    "text-embedding-ada-002": 1536,
}


class OpenAIEmbedder(EmbeddingProvider):
    def __init__(self, model: str, api_key: str | None) -> None:
        try:
            from openai import OpenAI
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("openai package missing; pip install openai") from e
        self._client = OpenAI(api_key=api_key) if api_key else OpenAI()
        self._model = model

    @property
    def dim(self) -> int:
        return _EMBED_DIMS.get(self._model, 1536)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        # OpenAI accepts up to 2048 inputs per call; chunked for safety
        out: list[list[float]] = []
        batch = list(texts)
        resp = self._client.embeddings.create(model=self._model, input=batch)
        out.extend(d.embedding for d in resp.data)
        return out


_embed_singleton: EmbeddingProvider | None = None


def get_embedder() -> EmbeddingProvider:
    global _embed_singleton
    if _embed_singleton is None:
        provider = settings.embedding_provider.lower()
        if provider == "openai":
            _embed_singleton = OpenAIEmbedder(settings.embedding_model, settings.openai_api_key)
        else:
            raise ValueError(f"Unknown embedding provider: {provider}")
        logger.info(
            "embedder_initialized", provider=provider, model=settings.embedding_model,
            dim=_embed_singleton.dim,
        )
    return _embed_singleton
