"""Filesystem-based DiaryStore — keeps the canonical diary text outside the
vector store so we always have ground truth even if embeddings get regenerated.

Production drop-in: Postgres `diary_entries` table partitioned by user_id.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..config import settings
from ..core import get_logger
from ..core.interfaces import DiaryStore
from ..core.schemas import DiaryEntry

logger = get_logger(__name__)


class FileDiaryStore(DiaryStore):
    def __init__(self, base_path: Path | None = None) -> None:
        # We persist diaries inside the profile path tree:
        # <profile_path>/diaries/<user_id>_<pet_id>.json (a list)
        base = Path(base_path or settings.profile_path) / "diaries"
        base.mkdir(parents=True, exist_ok=True)
        self._base = base

    def _path(self, user_id: str, pet_id: str) -> Path:
        return self._base / f"{user_id}_{pet_id}.json"

    def _load_all(self, user_id: str, pet_id: str) -> list[DiaryEntry]:
        p = self._path(user_id, pet_id)
        if not p.exists():
            return []
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            return [DiaryEntry.model_validate(d) for d in data]
        except Exception as e:
            logger.warning("diary_store_load_failed", error=str(e))
            return []

    def _save_all(self, user_id: str, pet_id: str, entries: list[DiaryEntry]) -> None:
        p = self._path(user_id, pet_id)
        p.write_text(
            json.dumps([e.model_dump(mode="json") for e in entries], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def save(self, entry: DiaryEntry) -> None:
        all_ = self._load_all(entry.user_id, entry.pet_id)
        # upsert by diary_id
        all_ = [e for e in all_ if e.diary_id != entry.diary_id]
        all_.append(entry)
        all_.sort(key=lambda e: e.date)
        self._save_all(entry.user_id, entry.pet_id, all_)

    def get(self, user_id: str, pet_id: str, diary_id: str) -> DiaryEntry | None:
        for e in self._load_all(user_id, pet_id):
            if e.diary_id == diary_id:
                return e
        return None

    def list_all(self, user_id: str, pet_id: str) -> list[DiaryEntry]:
        return self._load_all(user_id, pet_id)


_singleton: FileDiaryStore | None = None


def get_diary_store() -> DiaryStore:
    global _singleton
    if _singleton is None:
        _singleton = FileDiaryStore()
    return _singleton
