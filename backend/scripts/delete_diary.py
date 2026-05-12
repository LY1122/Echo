"""Delete a diary entry from all stores (DiaryStore, Chroma, Context Graph,
uploaded photo file).

This is the "tombstone" pass we'd implement properly in production with soft
delete + audit log; for the MVP a hard delete is fine.

Usage:
    cd backend && python -m scripts.delete_diary diary_13fd4c55
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from echo.config import settings  # noqa: E402
from echo.core import setup_logging  # noqa: E402
from echo.memory import get_diary_store, get_graph_store, get_vector_store  # noqa: E402


def _delete_from_diary_store(user_id: str, pet_id: str, diary_id: str) -> bool:
    """DiaryStore has no delete() — rewrite the json file without the target."""
    base = Path(settings.profile_path) / "diaries"
    path = base / f"{user_id}_{pet_id}.json"
    if not path.exists():
        return False
    arr = json.loads(path.read_text(encoding="utf-8"))
    before = len(arr)
    arr = [e for e in arr if e.get("diary_id") != diary_id]
    if len(arr) == before:
        return False
    path.write_text(json.dumps(arr, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[delete] diary_store: removed (rewrote {path.name})")
    return True


def _delete_from_chroma(user_id: str, pet_id: str, diary_id: str) -> int:
    vstore = get_vector_store()
    coll = vstore._coll(user_id, pet_id)  # type: ignore[attr-defined]
    # All chunk ids for this diary are diary_id::N
    res = coll.get(where={"diary_id": diary_id})
    ids = res.get("ids") or []
    if not ids:
        return 0
    coll.delete(ids=ids)
    print(f"[delete] chroma: removed {len(ids)} chunk(s) → {ids}")
    return len(ids)


def _delete_from_graph(user_id: str, pet_id: str, diary_id: str) -> int:
    graph = get_graph_store()
    g = graph._g  # type: ignore[attr-defined]
    diary_node_id = f"diary::{diary_id}"
    if diary_node_id not in g:
        return 0
    # collect outgoing nodes that exist only for this diary so we can
    # optionally GC them (we just remove edges; orphan cleanup left to a
    # separate pass).
    edge_ids = list(g.in_edges(diary_node_id)) + list(g.out_edges(diary_node_id))
    g.remove_node(diary_node_id)
    # also drop the photo node if any
    photo_node_id = f"photo::{diary_id}"
    if photo_node_id in g:
        g.remove_node(photo_node_id)
    graph.persist()
    print(f"[delete] graph: removed node {diary_node_id} + photo, {len(edge_ids)} edges dropped")
    return 1


def _delete_uploaded_file(user_id: str, pet_id: str, diary_id: str) -> bool:
    """If the diary's photo was an upload (vs. seed), remove the file."""
    upload_dir = settings.seed_path.parent / "uploads"
    if not upload_dir.exists():
        return False
    deleted = 0
    for f in upload_dir.glob(f"{diary_id}.*"):
        f.unlink()
        deleted += 1
        print(f"[delete] file: {f}")
    return deleted > 0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("diary_id", help="diary id to delete (e.g. diary_13fd4c55)")
    parser.add_argument("--user-id", default=settings.default_user_id)
    parser.add_argument("--pet-id", default=settings.default_pet_id)
    args = parser.parse_args()

    setup_logging()

    print(f"[delete] target: {args.diary_id} ({args.user_id}/{args.pet_id})")
    n_diary = _delete_from_diary_store(args.user_id, args.pet_id, args.diary_id)
    n_chroma = _delete_from_chroma(args.user_id, args.pet_id, args.diary_id)
    n_graph = _delete_from_graph(args.user_id, args.pet_id, args.diary_id)
    _delete_uploaded_file(args.user_id, args.pet_id, args.diary_id)

    if not (n_diary or n_chroma or n_graph):
        print(f"[delete] WARNING — nothing was deleted; diary id may not exist")
        sys.exit(1)
    print("[delete] DONE")


if __name__ == "__main__":
    main()
