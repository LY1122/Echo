"""Filesystem JSON adapter implementing ProfileStore.

Production drop-in: Postgres row + Redis cache; same interface.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..config import settings
from ..core import get_logger
from ..core.interfaces import ProfileStore
from ..core.schemas import PetProfile

logger = get_logger(__name__)


class FileProfileStore(ProfileStore):
    def __init__(self, base_path: Path | None = None) -> None:
        self._base = Path(base_path or settings.profile_path)
        self._base.mkdir(parents=True, exist_ok=True)

    def _path(self, user_id: str, pet_id: str) -> Path:
        return self._base / f"{user_id}_{pet_id}.json"

    def get(self, user_id: str, pet_id: str) -> PetProfile | None:
        p = self._path(user_id, pet_id)
        if not p.exists():
            return None
        return PetProfile.model_validate_json(p.read_text(encoding="utf-8"))

    def upsert(self, profile: PetProfile) -> None:
        p = self._path(profile.user_id, profile.pet_id)
        p.write_text(profile.model_dump_json(indent=2), encoding="utf-8")
        logger.info("profile_upserted", user_id=profile.user_id, pet_id=profile.pet_id)


_singleton: FileProfileStore | None = None


def get_profile_store() -> ProfileStore:
    global _singleton
    if _singleton is None:
        _singleton = FileProfileStore()
    return _singleton
