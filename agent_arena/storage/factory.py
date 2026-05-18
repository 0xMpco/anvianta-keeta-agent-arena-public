from __future__ import annotations

import os
from pathlib import Path

from agent_arena.storage.base import StorageInterfaceV1
from agent_arena.storage.local_jsonl import LocalFileStorage
from agent_arena.storage.sqlite_storage import SQLiteStorage

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SQLITE_PATH = ROOT / "runtime" / "storage" / "agent_arena.sqlite"


def create_storage_backend(*, base_dir: Path, backend: str | None = None) -> StorageInterfaceV1:
    selected = (backend or os.getenv("ANVIANTA_STORAGE_BACKEND", "local_file")).strip().lower()
    if selected == "local_file":
        return LocalFileStorage(base_dir)
    if selected == "sqlite":
        return SQLiteStorage(DEFAULT_SQLITE_PATH)
    raise ValueError(f"unsupported storage backend: {selected}")
