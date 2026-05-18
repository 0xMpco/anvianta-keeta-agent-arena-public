from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.key_audit import KeyAuditEventV1
from agent_arena.security.agent_id import validate_agent_id
from agent_arena.storage.base import StorageInterfaceV1
from agent_arena.storage.local_jsonl import LocalFileStorage


class RegistryEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: str = Field(min_length=3, max_length=128)
    public_key_id: str = Field(min_length=3, max_length=128)
    public_key: str = Field(min_length=16, max_length=256)
    created_at: datetime
    status: str = Field(default="active", min_length=3, max_length=32)


class PublicKeyRegistry:
    def __init__(self, path: Path, *, audit_log_path: Path | None = None, storage: StorageInterfaceV1 | None = None) -> None:
        self.path = path
        self.storage: StorageInterfaceV1 = storage or LocalFileStorage(path.parent)
        self.audit_log_path = audit_log_path or (path.parent / "public_key_audit_log_v1.jsonl")

    def _canonical_hash(self, payload: dict[str, object]) -> str:
        text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return f"sha256:{hashlib.sha256(text.encode('utf-8')).hexdigest()}"

    def _load_rows(self) -> list[RegistryEntry]:
        payload = self.storage.read_json(self.path.name)
        rows = payload.get("keys", []) if isinstance(payload, dict) else []
        return [RegistryEntry.model_validate(row) for row in rows]

    def _save_rows(self, rows: list[RegistryEntry]) -> None:
        body = {
            "schema_version": "agent_arena.public_key_registry.v1",
            "updated_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "keys": [row.model_dump(mode="json") for row in rows],
        }
        self.storage.atomic_write_json(self.path.name, body)

    def _read_audit_events(self) -> list[KeyAuditEventV1]:
        rows = self.storage.read_jsonl(self.audit_log_path.name)
        return [KeyAuditEventV1.model_validate(row) for row in rows]

    def _append_audit_event(
        self,
        *,
        event_type: str,
        agent_id: str,
        public_key_id: str,
        previous_status: str | None,
        new_status: str | None,
    ) -> KeyAuditEventV1:
        events = self._read_audit_events()
        prev_hash = events[-1].event_hash if events else None
        occurred = datetime.now(UTC).replace(microsecond=0)
        event = KeyAuditEventV1(
            event_id=f"keyevt_{uuid4().hex[:16]}",
            event_type=event_type,  # type: ignore[arg-type]
            agent_id=agent_id,
            public_key_id=public_key_id,
            occurred_at=occurred,
            previous_status=previous_status,
            new_status=new_status,
            previous_event_hash=prev_hash,
            event_hash="sha256:" + "0" * 64,
        )
        event_hash = self._canonical_hash(event.model_dump(mode="json", exclude={"event_hash"}))
        event = event.model_copy(update={"event_hash": event_hash})
        self.storage.append_jsonl(self.audit_log_path.name, event.model_dump(mode="json"))
        return event

    def register(self, *, agent_id: str, public_key_id: str, public_key: str, status: str = "active") -> RegistryEntry:
        validate_agent_id(agent_id, field_name="registry.agent_id")
        rows = self._load_rows()
        for row in rows:
            if row.public_key_id == public_key_id:
                raise ValueError(f"public_key_id already exists: {public_key_id}")
        entry = RegistryEntry(
            agent_id=agent_id,
            public_key_id=public_key_id,
            public_key=public_key,
            created_at=datetime.now(UTC).replace(microsecond=0),
            status=status,
        )
        rows.append(entry)
        self._save_rows(rows)
        self._append_audit_event(
            event_type="key_registered",
            agent_id=agent_id,
            public_key_id=public_key_id,
            previous_status=None,
            new_status=status,
        )
        return entry

    def lookup(self, public_key_id: str) -> RegistryEntry | None:
        for row in self._load_rows():
            if row.public_key_id == public_key_id:
                return row
        return None

    def update_status(self, *, public_key_id: str, new_status: str) -> RegistryEntry:
        rows = self._load_rows()
        for idx, row in enumerate(rows):
            if row.public_key_id == public_key_id:
                updated = row.model_copy(update={"status": new_status})
                rows[idx] = updated
                self._save_rows(rows)
                self._append_audit_event(
                    event_type=("key_revoked" if new_status == "revoked" else "key_status_changed"),
                    agent_id=row.agent_id,
                    public_key_id=public_key_id,
                    previous_status=row.status,
                    new_status=new_status,
                )
                return updated
        raise ValueError(f"unknown public_key_id: {public_key_id}")

    def revoke(self, *, public_key_id: str) -> RegistryEntry:
        return self.update_status(public_key_id=public_key_id, new_status="revoked")

    def rotate(self, *, agent_id: str, old_public_key_id: str, new_public_key_id: str, new_public_key: str) -> RegistryEntry:
        old = self.lookup(old_public_key_id)
        if old is None:
            raise ValueError(f"unknown old public_key_id: {old_public_key_id}")
        if old.agent_id != agent_id:
            raise ValueError("old key ownership mismatch")
        self.update_status(public_key_id=old_public_key_id, new_status="rotated")
        entry = self.register(agent_id=agent_id, public_key_id=new_public_key_id, public_key=new_public_key, status="active")
        self._append_audit_event(
            event_type="key_rotated",
            agent_id=agent_id,
            public_key_id=new_public_key_id,
            previous_status="rotated",
            new_status="active",
        )
        return entry
