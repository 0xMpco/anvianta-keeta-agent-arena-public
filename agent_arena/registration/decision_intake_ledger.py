from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.agent_decision_submission_v1 import AgentDecisionSubmissionRecordV1
from agent_arena.contracts.decision_intake_ledger_v1 import (
    DecisionIntakeLedgerEntryV1,
    DecisionIntakeLedgerManifestV1,
    DecisionIntakeLedgerSourceV1,
    DecisionIntakeLedgerValidationResultV1,
    DecisionIntakeLedgerWriteResultV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash, sha256_file
from agent_arena.sdk.signing import decision_payload_hash
from agent_arena.storage.base import StorageInterfaceV1
from agent_arena.storage.local_jsonl import LocalFileStorage


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DECISION_INTAKE_LEDGER_PATH = ROOT / "artifacts" / "decision_intake_ledger" / "decision_intake_ledger.jsonl"
DEFAULT_DECISION_INTAKE_LEDGER_MANIFEST_PATH = (
    ROOT / "artifacts" / "decision_intake_ledger" / "decision_intake_ledger_manifest.json"
)


def _hash_payload(payload: dict[str, Any]) -> str:
    return decision_payload_hash(payload)


def _entry_hash(entry: DecisionIntakeLedgerEntryV1) -> str:
    payload = entry.model_dump(mode="json", exclude={"entry_hash"})
    return _hash_payload(payload)


def _build_chain_hash(entries: list[DecisionIntakeLedgerEntryV1]) -> str | None:
    if not entries:
        return None
    return canonical_json_hash([entry.entry_hash for entry in entries])


def read_decision_intake_ledger(
    *,
    ledger_path: Path = DEFAULT_DECISION_INTAKE_LEDGER_PATH,
    storage: StorageInterfaceV1 | None = None,
) -> list[DecisionIntakeLedgerEntryV1]:
    local_storage: StorageInterfaceV1 = storage or LocalFileStorage(ledger_path.parent)
    rows_raw = local_storage.read_jsonl(ledger_path.name)
    rows: list[DecisionIntakeLedgerEntryV1] = []
    for line_number, payload in enumerate(rows_raw, start=1):
        try:
            rows.append(DecisionIntakeLedgerEntryV1.model_validate(payload))
        except Exception as exc:
            raise ValueError(f"invalid ledger row at line {line_number}: {exc}") from exc
    return rows


def append_decision_intake_entry(
    *,
    submission_record: AgentDecisionSubmissionRecordV1,
    source: DecisionIntakeLedgerSourceV1 = "local_demo",
    rejection_reason: str | None = None,
    metadata: dict[str, Any] | None = None,
    created_at: datetime | None = None,
    ledger_path: Path = DEFAULT_DECISION_INTAKE_LEDGER_PATH,
    storage: StorageInterfaceV1 | None = None,
) -> DecisionIntakeLedgerWriteResultV1:
    local_storage: StorageInterfaceV1 = storage or LocalFileStorage(ledger_path.parent)
    entries = read_decision_intake_ledger(ledger_path=ledger_path, storage=local_storage)
    sequence_number = len(entries) + 1
    previous_entry_hash = entries[-1].entry_hash if entries else None

    ts = (created_at or submission_record.created_at).astimezone(UTC).replace(microsecond=0)
    base_payload = {
        "sequence_number": sequence_number,
        "created_at": ts.isoformat().replace("+00:00", "Z"),
        "agent_id": submission_record.agent_id,
        "enrollment_id": submission_record.enrollment_id,
        "arena_type": submission_record.arena_type.value,
        "decision_id": submission_record.decision_id,
        "submission_status": submission_record.status.value,
        "submission_record_hash": submission_record.submission_hash,
        "previous_entry_hash": previous_entry_hash,
        "source": source,
        "rejection_reason": rejection_reason,
        "metadata": metadata or {},
    }
    prehash = _hash_payload(base_payload).split(":", 1)[1]
    ledger_entry_id = f"decision_intake_{sequence_number:06d}_{prehash[:10]}"

    entry_payload = {
        "schema_version": "agent_arena.decision_intake_ledger_entry.v1",
        "ledger_entry_id": ledger_entry_id,
        "sequence_number": sequence_number,
        "created_at": ts.isoformat().replace("+00:00", "Z"),
        "agent_id": submission_record.agent_id,
        "enrollment_id": submission_record.enrollment_id,
        "arena_type": submission_record.arena_type.value,
        "decision_id": submission_record.decision_id,
        "submission_status": submission_record.status.value,
        "submission_record_hash": submission_record.submission_hash,
        "previous_entry_hash": previous_entry_hash,
        "source": source,
        "rejection_reason": rejection_reason,
        "metadata": metadata or {},
    }
    entry_hash = _hash_payload(entry_payload)

    entry = DecisionIntakeLedgerEntryV1(
        ledger_entry_id=ledger_entry_id,
        sequence_number=sequence_number,
        created_at=ts,
        agent_id=submission_record.agent_id,
        enrollment_id=submission_record.enrollment_id,
        arena_type=submission_record.arena_type,
        decision_id=submission_record.decision_id,
        submission_status=submission_record.status,
        submission_record_hash=submission_record.submission_hash,
        previous_entry_hash=previous_entry_hash,
        entry_hash=entry_hash,
        source=source,
        rejection_reason=rejection_reason,
        metadata=metadata or {},
    )
    local_storage.append_jsonl(ledger_path.name, entry.model_dump(mode="json"))

    return DecisionIntakeLedgerWriteResultV1(
        ledger_path=str(ledger_path),
        ledger_entry=entry,
        entry_count=sequence_number,
        ledger_file_hash=sha256_file(ledger_path),
    )


def validate_decision_intake_ledger(
    *,
    ledger_path: Path = DEFAULT_DECISION_INTAKE_LEDGER_PATH,
    storage: StorageInterfaceV1 | None = None,
) -> DecisionIntakeLedgerValidationResultV1:
    try:
        entries = read_decision_intake_ledger(ledger_path=ledger_path, storage=storage)
    except ValueError as exc:
        return DecisionIntakeLedgerValidationResultV1(
            ledger_path=str(ledger_path),
            entry_count=0,
            first_entry_hash=None,
            last_entry_hash=None,
            chain_ok=False,
            errors=[str(exc)],
            ledger_file_hash=(sha256_file(ledger_path) if ledger_path.exists() else None),
            chain_hash=None,
        )

    errors: list[str] = []
    previous_hash: str | None = None
    for expected_sequence, entry in enumerate(entries, start=1):
        if entry.sequence_number != expected_sequence:
            errors.append(
                f"sequence mismatch at position {expected_sequence}: expected={expected_sequence} actual={entry.sequence_number}"
            )
        if expected_sequence == 1 and entry.previous_entry_hash is not None:
            errors.append("first entry must have previous_entry_hash=null")
        if expected_sequence > 1 and entry.previous_entry_hash != previous_hash:
            errors.append(
                f"previous hash mismatch at sequence {entry.sequence_number}: expected={previous_hash} actual={entry.previous_entry_hash}"
            )
        expected_hash = _entry_hash(entry)
        if entry.entry_hash != expected_hash:
            errors.append(
                f"entry hash mismatch at sequence {entry.sequence_number}: expected={expected_hash} actual={entry.entry_hash}"
            )
        previous_hash = entry.entry_hash

    return DecisionIntakeLedgerValidationResultV1(
        ledger_path=str(ledger_path),
        entry_count=len(entries),
        first_entry_hash=(entries[0].entry_hash if entries else None),
        last_entry_hash=(entries[-1].entry_hash if entries else None),
        chain_ok=(len(errors) == 0),
        errors=errors,
        ledger_file_hash=(sha256_file(ledger_path) if ledger_path.exists() else None),
        chain_hash=_build_chain_hash(entries),
    )


def build_decision_intake_manifest(
    *,
    ledger_path: Path = DEFAULT_DECISION_INTAKE_LEDGER_PATH,
    manifest_path: Path = DEFAULT_DECISION_INTAKE_LEDGER_MANIFEST_PATH,
    generated_at: datetime | None = None,
    storage: StorageInterfaceV1 | None = None,
) -> DecisionIntakeLedgerManifestV1:
    local_storage: StorageInterfaceV1 = storage or LocalFileStorage(manifest_path.parent)
    entries = read_decision_intake_ledger(ledger_path=ledger_path, storage=storage)
    validation = validate_decision_intake_ledger(ledger_path=ledger_path, storage=storage)

    source_counts = Counter([entry.source for entry in entries])
    status_counts = Counter([entry.submission_status.value for entry in entries])
    ts = (generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    manifest_without_hash = {
        "schema_version": "agent_arena.decision_intake_ledger_manifest.v1",
        "generated_at": ts.isoformat().replace("+00:00", "Z"),
        "ledger_path": str(ledger_path),
        "entry_count": len(entries),
        "first_entry_hash": (entries[0].entry_hash if entries else None),
        "last_entry_hash": (entries[-1].entry_hash if entries else None),
        "chain_hash": validation.chain_hash,
        "ledger_file_hash": validation.ledger_file_hash,
        "source_counts": dict(sorted(source_counts.items())),
        "status_counts": dict(sorted(status_counts.items())),
        "chain_ok": validation.chain_ok,
        "validation_errors": validation.errors,
    }
    manifest_hash_input = dict(manifest_without_hash)
    manifest_hash_input.pop("generated_at", None)
    manifest_hash = canonical_json_hash(manifest_hash_input)

    manifest = DecisionIntakeLedgerManifestV1(
        generated_at=ts,
        ledger_path=str(ledger_path),
        entry_count=len(entries),
        first_entry_hash=(entries[0].entry_hash if entries else None),
        last_entry_hash=(entries[-1].entry_hash if entries else None),
        chain_hash=validation.chain_hash,
        ledger_file_hash=validation.ledger_file_hash,
        source_counts=dict(sorted(source_counts.items())),
        status_counts=dict(sorted(status_counts.items())),
        chain_ok=validation.chain_ok,
        validation_errors=validation.errors,
        manifest_hash=manifest_hash,
    )
    local_storage.atomic_write_json(manifest_path.name, manifest.model_dump(mode="json"))
    return manifest
