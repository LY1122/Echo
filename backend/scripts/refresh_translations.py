"""Refresh display-only fields (translations) without re-ingesting.

Why a separate script:
- `bootstrap_seed.py` does a full re-ingest (vision + LLM extraction + embedding),
  which is slow and consumes API tokens.
- Translations (`*_en`, `text_en`) are display-only and do NOT change the
  retrieval pipeline. So we just refresh the source-of-truth files:
    - ProfileStore (data/profiles/<user>_<pet>.json)
    - DiaryStore   (data/profiles/diaries/<user>_<pet>.json)

This preserves the already-extracted entities (activities, emotions, places,
people, image_description) on each diary entry.

Run:
    cd backend && python -m scripts.refresh_translations
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Ensure we can import echo when run as a script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from echo.config import settings  # noqa: E402
from echo.core import setup_logging  # noqa: E402
from echo.core.schemas import DiaryEntry, PetProfile  # noqa: E402
from echo.memory import get_diary_store, get_profile_store  # noqa: E402


_TRANSLATION_FIELDS = {
    "name_en",
    "nickname",
    "breed_en",
    "personality_en",
    "habits_en",
    "physical_marks_en",
    "favorite_places_en",
    "favorite_activities_en",
    "favorite_foods_en",
    "key_people_en",
    "skills_en",
    "understood_words_en",
    "medical_history_en",
}


def refresh_profile() -> None:
    seed = settings.seed_path / "profile.json"
    if not seed.exists():
        print(f"[refresh] seed profile not found: {seed}", file=sys.stderr)
        sys.exit(1)
    profile = PetProfile.model_validate_json(seed.read_text(encoding="utf-8"))
    get_profile_store().upsert(profile)
    print(
        f"[refresh] profile upserted: {profile.name} ({profile.user_id}/{profile.pet_id})"
    )


def refresh_diaries() -> None:
    seed = settings.seed_path / "diaries.json"
    if not seed.exists():
        print(f"[refresh] seed diaries not found: {seed}", file=sys.stderr)
        sys.exit(1)
    raw_entries = json.loads(seed.read_text(encoding="utf-8"))
    store = get_diary_store()

    n_updated = 0
    n_added = 0
    for raw in raw_entries:
        diary_id = raw["diary_id"]
        user_id = raw["user_id"]
        pet_id = raw["pet_id"]
        existing = store.get(user_id, pet_id, diary_id)
        if existing is None:
            # entry missing entirely — save as-is (this means user added a new
            # diary in seed but didn't ingest; we keep going but warn)
            entry = DiaryEntry.model_validate(raw)
            store.save(entry)
            n_added += 1
            print(f"[refresh] {diary_id}: ADDED (no prior ingest; entities empty)")
            continue

        # merge: keep existing extracted entities, replace display fields
        merged = existing.model_dump()
        # update display fields from seed
        for k in [
            "date",
            "text",
            "text_en",
            "photo_path",
            "extra_photos",
            "location",  # may be set in seed
        ]:
            if k in raw:
                merged[k] = raw[k]
        new_entry = DiaryEntry.model_validate(merged)
        store.save(new_entry)
        n_updated += 1
        print(
            f"[refresh] {diary_id}: updated "
            f"(text_en={'✓' if new_entry.text_en else '—'} "
            f"extras={len(new_entry.extra_photos)})"
        )

    print(f"[refresh] DONE — updated={n_updated} added={n_added}")


def main() -> None:
    setup_logging()
    refresh_profile()
    refresh_diaries()


if __name__ == "__main__":
    main()
