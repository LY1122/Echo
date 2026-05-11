"""Diary ingestion + listing endpoints."""
from __future__ import annotations

import shutil
import uuid
from datetime import date as date_cls
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile

from ...core.schemas import DiaryEntry, TenantContext
from ...memory import get_diary_store
from ...orchestrator import run_ingest
from ..deps import tenant

router = APIRouter(prefix="/api/diary", tags=["diary"])

_PHOTO_DIR = Path("data/uploads")
_PHOTO_DIR.mkdir(parents=True, exist_ok=True)


@router.get("")
def list_diaries(t: TenantContext = Depends(tenant)) -> list[dict]:
    return [e.model_dump(mode="json") for e in get_diary_store().list_all(t.user_id, t.pet_id)]


@router.post("")
async def post_diary(
    text: str = Form(...),
    diary_date: str | None = Form(default=None),
    location: str | None = Form(default=None),
    photo: UploadFile | None = File(default=None),
    t: TenantContext = Depends(tenant),
) -> dict:
    diary_id = f"diary_{uuid.uuid4().hex[:8]}"
    photo_path: str | None = None
    if photo and photo.filename:
        suffix = Path(photo.filename).suffix or ".jpg"
        target = _PHOTO_DIR / f"{diary_id}{suffix}"
        with target.open("wb") as f:
            shutil.copyfileobj(photo.file, f)
        photo_path = str(target)

    entry = DiaryEntry(
        diary_id=diary_id,
        user_id=t.user_id,
        pet_id=t.pet_id,
        date=diary_date or date_cls.today().isoformat(),
        text=text,
        photo_path=photo_path,
        location=location,
    )
    summary = run_ingest(entry)
    return {"diary": entry.model_dump(mode="json"), "ingest": summary}
