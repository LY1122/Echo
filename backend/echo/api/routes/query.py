"""Retrieval (Q&A) endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ...core.schemas import TenantContext
from ...orchestrator import run_query
from ..deps import tenant

router = APIRouter(prefix="/api/query", tags=["query"])


class QueryRequest(BaseModel):
    query: str


@router.post("")
def query_endpoint(req: QueryRequest, t: TenantContext = Depends(tenant)) -> dict:
    return run_query(t.user_id, t.pet_id, req.query)
