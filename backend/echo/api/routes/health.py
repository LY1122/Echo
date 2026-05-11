"""Health / readiness probes."""
from __future__ import annotations

from fastapi import APIRouter

from ...config import settings
from ...memory import get_vector_store

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("")
def health() -> dict:
    return {
        "status": "ok",
        "env": settings.env,
        "llm_provider": settings.llm_provider,
        "embedding_model": settings.embedding_model,
    }


@router.get("/ready")
def ready() -> dict:
    n = get_vector_store().count(settings.default_user_id, settings.default_pet_id)
    return {"vector_count": n, "ready": n > 0}
