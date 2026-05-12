"""Incrementally ingest specific diaries by id (or all that are not yet in the
vector store).

Why a separate script:
- `bootstrap_seed.py` re-ingests everything. For demo prep we often want to add
  a couple of new entries (e.g. photo-only stories used to showcase multimodal
  retrieval) without paying to re-run vision/LLM for the 16 already-ingested
  diaries.

Usage:
    cd backend && python -m scripts.ingest_one diary_017 diary_018
    # or to ingest all entries in seed/diaries.json that aren't yet ingested:
    cd backend && python -m scripts.ingest_one --missing
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from echo.agents import ingest_diary  # noqa: E402
from echo.config import settings  # noqa: E402
from echo.core import setup_logging  # noqa: E402
from echo.core.schemas import DiaryEntry  # noqa: E402
from echo.memory import get_diary_store  # noqa: E402


def _load_seed_entries() -> list[dict]:
    seed = settings.seed_path / "diaries.json"
    if not seed.exists():
        print(f"[ingest] seed not found: {seed}", file=sys.stderr)
        sys.exit(1)
    return json.loads(seed.read_text(encoding="utf-8"))


def _ingest_ids(target_ids: list[str]) -> None:
    raw_entries = _load_seed_entries()
    by_id = {e["diary_id"]: e for e in raw_entries}
    missing = [tid for tid in target_ids if tid not in by_id]
    if missing:
        print(f"[ingest] not in seed: {missing}", file=sys.stderr)
        sys.exit(2)

    for tid in target_ids:
        raw = by_id[tid]
        entry = DiaryEntry.model_validate(raw)
        summary = ingest_diary(entry)
        print(
            f"[ingest] {entry.diary_id}: "
            f"image_described={summary['image_described']} "
            f"chunks={summary['n_chunks']} "
            f"places={summary['extracted']['places']} "
            f"activities={summary['extracted']['activities']}"
        )


def _ingest_missing() -> None:
    raw_entries = _load_seed_entries()
    store = get_diary_store()
    targets: list[str] = []
    for raw in raw_entries:
        diary_id = raw["diary_id"]
        user_id = raw["user_id"]
        pet_id = raw["pet_id"]
        existing = store.get(user_id, pet_id, diary_id)
        # we treat "no extracted activities AND no image_description" as a
        # heuristic for "never properly ingested" (works for our case)
        if existing is None or (
            not existing.activities and not existing.image_description
        ):
            targets.append(diary_id)
    if not targets:
        print("[ingest] nothing missing — everything looks ingested.")
        return
    print(f"[ingest] will ingest: {targets}")
    _ingest_ids(targets)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("ids", nargs="*", help="diary ids to ingest")
    parser.add_argument(
        "--missing",
        action="store_true",
        help="ingest every seed entry that isn't fully populated yet",
    )
    args = parser.parse_args()

    setup_logging()

    if args.missing:
        _ingest_missing()
    elif args.ids:
        _ingest_ids(args.ids)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
