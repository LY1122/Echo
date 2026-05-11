"""Bootstrap script — load seed profile + ingest 15 seed diaries.

Run once before starting the API for the first time:
    cd backend && python -m scripts.bootstrap_seed
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Ensure we can import echo when run as a script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from echo.agents import ingest_diary, ingest_profile_into_graph  # noqa: E402
from echo.config import settings  # noqa: E402
from echo.core import setup_logging  # noqa: E402
from echo.core.schemas import DiaryEntry, PetProfile  # noqa: E402
from echo.memory import get_profile_store  # noqa: E402


def main() -> None:
    setup_logging()
    seed_dir = settings.seed_path
    profile_path = seed_dir / "profile.json"
    diaries_path = seed_dir / "diaries.json"

    if not profile_path.exists() or not diaries_path.exists():
        print(f"Seed files not found in {seed_dir}", file=sys.stderr)
        sys.exit(1)

    # 1. Load profile
    profile = PetProfile.model_validate_json(profile_path.read_text(encoding="utf-8"))
    get_profile_store().upsert(profile)
    print(f"[bootstrap] profile loaded: {profile.name} ({profile.user_id}/{profile.pet_id})")

    # 2. Seed graph with profile-derived HAS_TRAIT edges
    n_edges = ingest_profile_into_graph(profile.user_id, profile.pet_id)
    print(f"[bootstrap] graph seeded with {n_edges} HAS_TRAIT edges")

    # 3. Ingest each diary
    raw_entries = json.loads(diaries_path.read_text(encoding="utf-8"))
    for raw in raw_entries:
        # the seed file uses "photo" key; map to photo_path
        if "photo" in raw and "photo_path" not in raw:
            raw["photo_path"] = raw.pop("photo")
        entry = DiaryEntry.model_validate(raw)
        summary = ingest_diary(entry)
        print(
            f"[bootstrap] ingested {entry.diary_id}: "
            f"chunks={summary['n_chunks']} "
            f"places={summary['extracted']['places']} "
            f"activities={summary['extracted']['activities']}"
        )

    print("[bootstrap] DONE")


if __name__ == "__main__":
    main()
