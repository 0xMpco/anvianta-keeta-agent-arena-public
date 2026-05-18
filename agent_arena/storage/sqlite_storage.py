from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterator

from agent_arena.storage.exceptions import StoragePathTraversalError


class SQLiteStorage:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), isolation_level=None)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS json_documents (
                    key TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jsonl_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS storage_metadata (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_jsonl_records_key_id ON jsonl_records(key, id)")

    @staticmethod
    def _normalize_key(path_or_key: str | Path) -> str:
        raw = str(path_or_key).strip()
        if not raw:
            raise StoragePathTraversalError("empty storage key")
        p = Path(raw)
        if p.is_absolute():
            raise StoragePathTraversalError(f"absolute storage key is not allowed: {raw}")
        if any(part in {"..", ""} for part in p.parts):
            raise StoragePathTraversalError(f"path traversal in storage key: {raw}")
        return p.as_posix()

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(UTC).replace(microsecond=0).isoformat()

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def ensure_dir(self, path_or_key: str | Path) -> None:
        _ = self._normalize_key(path_or_key)

    def append_jsonl(self, path_or_key: str | Path, record: dict[str, Any]) -> None:
        key = self._normalize_key(path_or_key)
        payload = json.dumps(record, ensure_ascii=True, sort_keys=True)
        with self._tx() as conn:
            conn.execute(
                "INSERT INTO jsonl_records(key, payload_json, created_at) VALUES(?, ?, ?)",
                (key, payload, self._now_iso()),
            )

    def read_jsonl(self, path_or_key: str | Path) -> list[dict[str, Any]]:
        key = self._normalize_key(path_or_key)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM jsonl_records WHERE key = ? ORDER BY id ASC",
                (key,),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for row in rows:
            value = json.loads(str(row["payload_json"]))
            if isinstance(value, dict):
                out.append(value)
        return out

    def write_json(self, path_or_key: str | Path, obj: dict[str, Any]) -> None:
        key = self._normalize_key(path_or_key)
        payload = json.dumps(obj, ensure_ascii=True, sort_keys=True)
        with self._tx() as conn:
            conn.execute(
                """
                INSERT INTO json_documents(key, payload_json, updated_at) VALUES(?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    payload_json=excluded.payload_json,
                    updated_at=excluded.updated_at
                """,
                (key, payload, self._now_iso()),
            )

    def atomic_write_json(self, path_or_key: str | Path, obj: dict[str, Any]) -> None:
        self.write_json(path_or_key, obj)

    def read_json(self, path_or_key: str | Path) -> dict[str, Any]:
        key = self._normalize_key(path_or_key)
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM json_documents WHERE key = ?", (key,)).fetchone()
        if row is None:
            return {}
        value = json.loads(str(row["payload_json"]))
        if isinstance(value, dict):
            return value
        return {"value": value}

    def exists(self, path_or_key: str | Path) -> bool:
        key = self._normalize_key(path_or_key)
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT 1 AS found FROM json_documents WHERE key = ?
                UNION ALL
                SELECT 1 AS found FROM jsonl_records WHERE key = ?
                LIMIT 1
                """,
                (key, key),
            ).fetchone()
        return row is not None
