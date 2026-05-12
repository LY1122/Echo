"""Embedding provider.

Three implementations behind a single `EmbeddingProvider` interface:

  - `openai`  → text-embedding-3-small (1536 dim, paid)
  - `local`   → all-MiniLM-L6-v2 via ChromaDB's bundled ONNX runtime
                (384 dim, free, no network, ~14 MB model)
  - `google`  → Gemini embedding-001 (768 dim, paid)

Switch at runtime via `ECHO_EMBEDDING_PROVIDER`. The MVP defaults to `local`
so the system runs end-to-end without an OpenAI account; production uses
`openai` for higher-quality embeddings.
"""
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
    "all-MiniLM-L6-v2": 384,
    "models/embedding-001": 768,           # legacy, deprecated by Google
    "models/gemini-embedding-001": 3072,   # current, Matryoshka — can downscale at call time
    "models/gemini-embedding-2": 3072,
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
        resp = self._client.embeddings.create(model=self._model, input=list(texts))
        return [d.embedding for d in resp.data]


class LocalEmbedder(EmbeddingProvider):
    """Local sentence embeddings via ChromaDB's bundled ONNX runtime.

    Uses `all-MiniLM-L6-v2` (384 dim, ~14 MB). First call downloads the model;
    subsequent calls run entirely offline. Quality is sufficient for English
    + Chinese diary retrieval at MVP scale.
    """

    def __init__(self) -> None:
        # Lazy import so the dependency stays optional
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

        self._fn = DefaultEmbeddingFunction()
        self._model_name = "all-MiniLM-L6-v2"

    @property
    def dim(self) -> int:
        return _EMBED_DIMS[self._model_name]

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        out = self._fn(list(texts))
        # `out` is a list of np.ndarray[np.float32]; ChromaDB requires native
        # Python floats on the upsert path, so cast explicitly.
        return [[float(x) for x in v] for v in out]


class GeminiEmbedder(EmbeddingProvider):
    def __init__(self, model: str, api_key: str | None) -> None:
        import google.generativeai as genai

        if api_key:
            genai.configure(api_key=api_key)
        self._genai = genai
        self._model = model

    @property
    def dim(self) -> int:
        return _EMBED_DIMS.get(self._model, 768)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        out: list[list[float]] = []
        for t in texts:
            r = self._genai.embed_content(
                model=self._model, content=t, task_type="retrieval_document"
            )
            out.append(list(r["embedding"]))
        return out


_embed_singleton: EmbeddingProvider | None = None


def get_embedder() -> EmbeddingProvider:
    global _embed_singleton
    if _embed_singleton is None:
        provider = settings.embedding_provider.lower()
        if provider == "openai":
            _embed_singleton = OpenAIEmbedder(settings.embedding_model, settings.openai_api_key)
            model = settings.embedding_model
        elif provider == "local":
            _embed_singleton = LocalEmbedder()
            model = "all-MiniLM-L6-v2"
        elif provider == "google":
            _embed_singleton = GeminiEmbedder(
                settings.embedding_model if "embedding" in settings.embedding_model
                else "models/embedding-001",
                settings.google_api_key,
            )
            model = settings.embedding_model
        else:
            raise ValueError(f"Unknown embedding provider: {provider}")
        logger.info(
            "embedder_initialized",
            provider=provider,
            model=model,
            dim=_embed_singleton.dim,
        )
    return _embed_singleton
