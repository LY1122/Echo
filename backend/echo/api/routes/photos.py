"""Photo serving — exposes seed and uploaded photos as HTTP static files.

Why a dedicated route (not StaticFiles): we want a single, swappable seam.
Production drops in: presigned S3 URLs + auth check + image transform CDN —
call sites unchanged.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ...config import settings
from ...tools.vision import resolve_photo_path

router = APIRouter(prefix="/api/photos", tags=["photos"])


_MIME_BY_SUFFIX = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".heic": "image/heic",
}


@router.get("/{filename}")
def get_photo(filename: str) -> FileResponse:
    # basic traversal guard
    if "/" in filename or ".." in filename:
        raise HTTPException(400, "invalid filename")
    p = resolve_photo_path(filename)
    if p is None or not p.exists():
        raise HTTPException(404, f"photo not found: {filename}")
    mime = _MIME_BY_SUFFIX.get(p.suffix.lower())
    if not mime:
        raise HTTPException(415, "unsupported media type")
    return FileResponse(
        p,
        media_type=mime,
        headers={"Cache-Control": "public, max-age=86400"},
    )
