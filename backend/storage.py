"""Simple JSON-file storage layer for MazeBreaker P0.

Each collection is a JSON file under backend/data/. Traces are stored per-run
under backend/data/traces/.
"""

from __future__ import annotations

import json
import os
import threading
from typing import Any

_DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
_TRACES_DIR = os.path.join(_DATA_DIR, "traces")
_LOCK = threading.Lock()

_FILES = {
    "tasks": "tasks.json",
    "runs": "runs.json",
    "capsules": "capsules.json",
    "guidance": "guidance.json",
    "benchmarks": "benchmarks.json",
    "corrections": "corrections.json",
    "evomap": "evomap_store.json",
}


def _path(collection: str) -> str:
    return os.path.join(_DATA_DIR, _FILES[collection])


def _ensure_dirs() -> None:
    os.makedirs(_DATA_DIR, exist_ok=True)
    os.makedirs(_TRACES_DIR, exist_ok=True)


def load(collection: str) -> list[dict[str, Any]]:
    _ensure_dirs()
    path = _path(collection)
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []


def save(collection: str, items: list[dict[str, Any]]) -> None:
    _ensure_dirs()
    with _LOCK:
        with open(_path(collection), "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)


def upsert(collection: str, item: dict[str, Any], key: str) -> None:
    items = load(collection)
    for i, existing in enumerate(items):
        if existing.get(key) == item.get(key):
            items[i] = item
            save(collection, items)
            return
    items.append(item)
    save(collection, items)


def get(collection: str, key: str, value: Any) -> dict[str, Any] | None:
    for item in load(collection):
        if item.get(key) == value:
            return item
    return None


# --------------------------------------------------------------------------- #
# Traces (per-run files)
# --------------------------------------------------------------------------- #
def save_trace(run_id: str, steps: list[dict[str, Any]]) -> None:
    _ensure_dirs()
    with open(os.path.join(_TRACES_DIR, f"{run_id}.json"), "w", encoding="utf-8") as f:
        json.dump(steps, f, ensure_ascii=False, indent=2)


def load_trace(run_id: str) -> list[dict[str, Any]]:
    path = os.path.join(_TRACES_DIR, f"{run_id}.json")
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
