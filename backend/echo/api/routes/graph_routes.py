"""Graph exploration endpoints."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse

from ...agents import diaries_for_label, export_full_graph_html, summarize_label
from ...core.schemas import TenantContext
from ...memory import get_graph_store
from ..deps import tenant

router = APIRouter(prefix="/api/graph", tags=["graph"])


@router.get("/json")
def graph_json(t: TenantContext = Depends(tenant)) -> dict:
    return get_graph_store().to_dict(t.user_id, t.pet_id)


@router.get("/html", response_class=HTMLResponse)
def graph_html(t: TenantContext = Depends(tenant)) -> HTMLResponse:
    out_path = Path("data/graph") / f"{t.user_id}_{t.pet_id}.html"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    export_full_graph_html(t.user_id, t.pet_id, out_path)
    if not out_path.exists():
        raise HTTPException(500, "graph render failed")
    return HTMLResponse(out_path.read_text(encoding="utf-8"))


@router.get("/node/{label}")
def graph_node(label: str, t: TenantContext = Depends(tenant)) -> dict:
    """Multi-hop convenience: label → diaries that mention it + LLM summary."""
    return summarize_label(t.user_id, t.pet_id, label)


@router.get("/node/{label}/diaries")
def graph_node_diaries(label: str, t: TenantContext = Depends(tenant)) -> list[dict]:
    return diaries_for_label(t.user_id, t.pet_id, label)
