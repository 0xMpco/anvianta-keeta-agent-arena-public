from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from agent_arena.storage.exceptions import StoragePathTraversalError


class LocalFileStorage:
    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir.resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve(self, path_or_key: str | Path) -> Path:
        candidate = Path(path_or_key)
        target = (self.base_dir / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()
        if not str(target).startswith(str(self.base_dir)):
            raise StoragePathTraversalError(f"path escapes storage base_dir: {path_or_key}")
        return target

    def ensure_dir(self, path_or_key: str | Path) -> None:
        self._resolve(path_or_key).mkdir(parents=True, exist_ok=True)

    def append_jsonl(self, path_or_key: str | Path, record: dict[str, Any]) -> None:
        path = self._resolve(path_or_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=True, sort_keys=True) + "\n")

    def read_jsonl(self, path_or_key: str | Path) -> list[dict[str, Any]]:
        path = self._resolve(path_or_key)
        if not path.exists():
            return []
        rows: list[dict[str, Any]] = []
        with path.open("r", encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line:
                    continue
                value = json.loads(line)
                if isinstance(value, dict):
                    rows.append(value)
        return rows

    def write_json(self, path_or_key: str | Path, obj: dict[str, Any]) -> None:
        path = self._resolve(path_or_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj, ensure_ascii=True, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def atomic_write_json(self, path_or_key: str | Path, obj: dict[str, Any]) -> None:
        path = self._resolve(path_or_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(prefix=".tmp_storage_", dir=str(path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(obj, ensure_ascii=True, indent=2, sort_keys=True) + "\n")
            Path(tmp_name).replace(path)
        finally:
            if Path(tmp_name).exists():
                Path(tmp_name).unlink(missing_ok=True)

    def read_json(self, path_or_key: str | Path) -> dict[str, Any]:
        path = self._resolve(path_or_key)
        if not path.exists():
            return {}
        value = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value, dict):
            return value
        return {"value": value}

    def exists(self, path_or_key: str | Path) -> bool:
        return self._resolve(path_or_key).exists()
