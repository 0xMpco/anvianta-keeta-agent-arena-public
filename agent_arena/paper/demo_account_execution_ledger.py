from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.demo_account_execution_adapter_v1 import DemoAccountExecutionResultV1
from agent_arena.contracts.demo_account_execution_ledger_v1 import (
    DemoAccountExecutionLedgerEntryV1,
    DemoAccountExecutionLedgerManifestV1,
    DemoAccountExecutionLedgerSourceV1,
    DemoAccountExecutionLedgerValidationResultV1,
    DemoAccountExecutionLedgerWriteResultV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash, sha256_file
from agent_arena.sdk.signing import decision_payload_hash
from agent_arena.storage.jsonl_store import append_jsonl


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_PATH = (
    ROOT / "artifacts" / "demo_account_execution_ledger" / "demo_account_execution_ledger.jsonl"
)
DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_MANIFEST_PATH = (
    ROOT / "artifacts" / "demo_account_execution_ledger" / "demo_account_execution_ledger_manifest.json"
)


def _hash(payload: dict[str, Any]) -> str:
    return decision_payload_hash(payload)


def _snapshot_hash(snapshot: dict[str, Any] | None) -> str | None:
    if snapshot is None:
        return None
    return canonical_json_hash(snapshot)


def _entry_hash(entry: DemoAccountExecutionLedgerEntryV1) -> str:
    payload = entry.model_dump(mode="json", exclude={"entry_hash"})
    return _hash(payload)


def _chain_hash(entries: list[DemoAccountExecutionLedgerEntryV1]) -> str | None:
    if not entries:
        return None
    return canonical_json_hash([row.entry_hash for row in entries])


def read_demo_account_execution_ledger(
    *,
    ledger_path: Path = DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
) -> list[DemoAccountExecutionLedgerEntryV1]:
    if not ledger_path.exists():
        return []
    rows: list[DemoAccountExecutionLedgerEntryV1] = []
    with ledger_path.open("r", encoding="utf-8") as fh:
        for line_number, raw in enumerate(fh, start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
                rows.append(DemoAccountExecutionLedgerEntryV1.model_validate(payload))
            except Exception as exc:
                raise ValueError(f"invalid execution ledger row at line {line_number}: {exc}") from exc
    return rows


def append_demo_account_execution_entry(
    *,
    execution_result: DemoAccountExecutionResultV1,
    source: DemoAccountExecutionLedgerSourceV1 = "local_demo",
    rejection_reason: str | None = None,
    metadata: dict[str, Any] | None = None,
    created_at: datetime | None = None,
    ledger_path: Path = DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
) -> DemoAccountExecutionLedgerWriteResultV1:
    entries = read_demo_account_execution_ledger(ledger_path=ledger_path)
    sequence_number = len(entries) + 1
    previous_entry_hash = entries[-1].entry_hash if entries else None
    ts = (created_at or execution_result.requested_at).astimezone(UTC).replace(microsecond=0)

    before_snapshot_hash = _snapshot_hash(execution_result.before_account_snapshot)
    after_snapshot_hash = _snapshot_hash(execution_result.after_account_snapshot)
    base = {
        "sequence_number": sequence_number,
        "created_at": ts.isoformat().replace("+00:00", "Z"),
        "agent_id": execution_result.agent_id,
        "enrollment_id": str(execution_result.metadata.get("enrollment_id") or "unknown_enrollment"),
        "arena_type": "DEMO_ACCOUNT_ARENA_V2",
        "decision_id": execution_result.decision_id,
        "execution_status": execution_result.status.value,
        "execution_result_hash": execution_result.execution_result_hash,
        "route_result_hash": execution_result.route_result_hash,
        "before_snapshot_hash": before_snapshot_hash,
        "after_snapshot_hash": after_snapshot_hash,
        "previous_entry_hash": previous_entry_hash,
        "source": source,
        "rejection_reason": rejection_reason,
        "metadata": metadata or {},
    }
    digest = _hash(base).split(":", 1)[1]
    ledger_entry_id = f"demo_exec_ledger_{sequence_number:06d}_{digest[:10]}"

    payload = {
        "schema_version": "agent_arena.demo_account_execution_ledger_entry.v1",
        "ledger_entry_id": ledger_entry_id,
        **base,
    }
    entry_hash = _hash(payload)
    entry = DemoAccountExecutionLedgerEntryV1(
        ledger_entry_id=ledger_entry_id,
        sequence_number=sequence_number,
        created_at=ts,
        agent_id=execution_result.agent_id,
        enrollment_id=str(execution_result.metadata.get("enrollment_id") or "unknown_enrollment"),
        arena_type="DEMO_ACCOUNT_ARENA_V2",
        decision_id=execution_result.decision_id,
        execution_status=execution_result.status.value,
        execution_result_hash=execution_result.execution_result_hash,
        route_result_hash=execution_result.route_result_hash,
        before_snapshot_hash=before_snapshot_hash,
        after_snapshot_hash=after_snapshot_hash,
        previous_entry_hash=previous_entry_hash,
        entry_hash=entry_hash,
        source=source,
        rejection_reason=rejection_reason,
        metadata=metadata or {},
    )
    append_jsonl(ledger_path, entry.model_dump(mode="json"))
    return DemoAccountExecutionLedgerWriteResultV1(
        ledger_path=str(ledger_path),
        ledger_entry=entry,
        entry_count=sequence_number,
        ledger_file_hash=sha256_file(ledger_path),
    )


def validate_demo_account_execution_ledger(
    *,
    ledger_path: Path = DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
) -> DemoAccountExecutionLedgerValidationResultV1:
    try:
        entries = read_demo_account_execution_ledger(ledger_path=ledger_path)
    except ValueError as exc:
        return DemoAccountExecutionLedgerValidationResultV1(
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
    for expected, row in enumerate(entries, start=1):
        if row.sequence_number != expected:
            errors.append(f"sequence mismatch at position {expected}: expected={expected} actual={row.sequence_number}")
        if expected == 1 and row.previous_entry_hash is not None:
            errors.append("first entry must have previous_entry_hash=null")
        if expected > 1 and row.previous_entry_hash != previous_hash:
            errors.append(
                f"previous hash mismatch at sequence {row.sequence_number}: expected={previous_hash} actual={row.previous_entry_hash}"
            )
        expected_hash = _entry_hash(row)
        if row.entry_hash != expected_hash:
            errors.append(f"entry hash mismatch at sequence {row.sequence_number}: expected={expected_hash} actual={row.entry_hash}")
        previous_hash = row.entry_hash

    return DemoAccountExecutionLedgerValidationResultV1(
        ledger_path=str(ledger_path),
        entry_count=len(entries),
        first_entry_hash=(entries[0].entry_hash if entries else None),
        last_entry_hash=(entries[-1].entry_hash if entries else None),
        chain_ok=(len(errors) == 0),
        errors=errors,
        ledger_file_hash=(sha256_file(ledger_path) if ledger_path.exists() else None),
        chain_hash=_chain_hash(entries),
    )


def build_demo_account_execution_ledger_manifest(
    *,
    ledger_path: Path = DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
    manifest_path: Path = DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> DemoAccountExecutionLedgerManifestV1:
    entries = read_demo_account_execution_ledger(ledger_path=ledger_path)
    validation = validate_demo_account_execution_ledger(ledger_path=ledger_path)
    status_counts = Counter([row.execution_status for row in entries])
    source_counts = Counter([row.source for row in entries])
    ts = (generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    payload = {
        "schema_version": "agent_arena.demo_account_execution_ledger_manifest.v1",
        "ledger_path": str(ledger_path),
        "entry_count": len(entries),
        "first_entry_hash": (entries[0].entry_hash if entries else None),
        "last_entry_hash": (entries[-1].entry_hash if entries else None),
        "chain_hash": validation.chain_hash,
        "ledger_file_hash": validation.ledger_file_hash,
        "status_counts": dict(sorted(status_counts.items())),
        "source_counts": dict(sorted(source_counts.items())),
        "chain_ok": validation.chain_ok,
        "validation_errors": validation.errors,
    }
    manifest_hash = canonical_json_hash(payload)
    manifest = DemoAccountExecutionLedgerManifestV1(
        generated_at=ts,
        ledger_path=str(ledger_path),
        entry_count=len(entries),
        first_entry_hash=(entries[0].entry_hash if entries else None),
        last_entry_hash=(entries[-1].entry_hash if entries else None),
        chain_hash=validation.chain_hash,
        ledger_file_hash=validation.ledger_file_hash,
        status_counts=dict(sorted(status_counts.items())),
        source_counts=dict(sorted(source_counts.items())),
        chain_ok=validation.chain_ok,
        validation_errors=validation.errors,
        manifest_hash=manifest_hash,
    )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return manifest
