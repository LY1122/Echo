"""Daily memory generation endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ...core.schemas import MemoryNarrative, TenantContext
from ...orchestrator import run_generate
from ..deps import tenant

router = APIRouter(prefix="/api/memories", tags=["memories"])


@router.post("/today", response_model=MemoryNarrative)
def memories_today(
    today: str | None = Query(default=None, description="ISO yyyy-mm-dd override"),
    t: TenantContext = Depends(tenant),
) -> MemoryNarrative:
    return run_generate(t.user_id, t.pet_id, today_iso=today)
