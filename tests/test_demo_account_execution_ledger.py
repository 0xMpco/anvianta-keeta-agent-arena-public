from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.demo_account_execution_adapter_v1 import DemoAccountExecutionResultV1
from agent_arena.paper.demo_account_execution_ledger import (
    append_demo_account_execution_entry,
    build_demo_account_execution_ledger_manifest,
    read_demo_account_execution_ledger,
    validate_demo_account_execution_ledger,
)
from scripts.run_demo_account_execution_adapter_demo import run_demo_account_execution_adapter_demo


def _results() -> list[DemoAccountExecutionResultV1]:
    payload = run_demo_account_execution_adapter_demo(
        output_path=Path("/tmp/demo_exec_adapter_for_ledger_tests.json"),
        manifest_path=Path("/tmp/demo_exec_adapter_manifest_for_ledger_tests.json"),
    )
    return [DemoAccountExecutionResultV1.model_validate(row["execution_result"]) for row in payload["results"]]


def test_append_first_execution_ledger_entry(tmp_path: Path) -> None:
    ledger_path = tmp_path / "demo_exec_ledger.jsonl"
    result = _results()[0]
    write = append_demo_account_execution_entry(
        execution_result=result,
        source="local_demo",
        metadata={"enrollment_id": "enr_0002"},
        created_at=result.requested_at,
        ledger_path=ledger_path,
    )
    assert write.entry_count == 1
    assert write.ledger_entry.sequence_number == 1
    assert write.ledger_entry.previous_entry_hash is None


def test_append_multiple_entries_and_previous_hash(tmp_path: Path) -> None:
    ledger_path = tmp_path / "demo_exec_ledger.jsonl"
    results = _results()[:3]
    first = append_demo_account_execution_entry(
        execution_result=results[0], source="local_demo", metadata={"enrollment_id": "enr_0002"}, ledger_path=ledger_path
    )
    second = append_demo_account_execution_entry(
        execution_result=results[1], source="local_demo", metadata={"enrollment_id": "enr_0002"}, ledger_path=ledger_path
    )
    assert first.ledger_entry.sequence_number == 1
    assert second.ledger_entry.sequence_number == 2
    assert second.ledger_entry.previous_entry_hash == first.ledger_entry.entry_hash


def test_validation_passes_on_valid_chain(tmp_path: Path) -> None:
    ledger_path = tmp_path / "demo_exec_ledger.jsonl"
    for row in _results()[:4]:
        append_demo_account_execution_entry(
            execution_result=row,
            source="local_demo",
            metadata={"enrollment_id": "enr_0002"},
            ledger_path=ledger_path,
        )
    validation = validate_demo_account_execution_ledger(ledger_path=ledger_path)
    assert validation.chain_ok is True
    assert validation.errors == []


def test_validation_fails_on_broken_chain(tmp_path: Path) -> None:
    ledger_path = tmp_path / "demo_exec_ledger.jsonl"
    for row in _results()[:2]:
        append_demo_account_execution_entry(
            execution_result=row,
            source="local_demo",
            metadata={"enrollment_id": "enr_0002"},
            ledger_path=ledger_path,
        )
    lines = [line for line in ledger_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    entry = json.loads(lines[1])
    entry["previous_entry_hash"] = "sha256:broken"
    lines[1] = json.dumps(entry, sort_keys=True, ensure_ascii=True)
    ledger_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    validation = validate_demo_account_execution_ledger(ledger_path=ledger_path)
    assert validation.chain_ok is False
    assert any("previous hash mismatch" in err for err in validation.errors)


def test_manifest_count_hash_deterministic(tmp_path: Path) -> None:
    ledger_path = tmp_path / "demo_exec_ledger.jsonl"
    manifest_a = tmp_path / "manifest_a.json"
    manifest_b = tmp_path / "manifest_b.json"
    for row in _results()[:5]:
        append_demo_account_execution_entry(
            execution_result=row,
            source="demo_script",
            metadata={"enrollment_id": "enr_0002"},
            ledger_path=ledger_path,
        )
    ts = datetime(2026, 5, 8, 21, 0, 0, tzinfo=UTC)
    a = build_demo_account_execution_ledger_manifest(ledger_path=ledger_path, manifest_path=manifest_a, generated_at=ts)
    b = build_demo_account_execution_ledger_manifest(ledger_path=ledger_path, manifest_path=manifest_b, generated_at=ts)
    assert a.entry_count == 5
    assert a.manifest_hash == b.manifest_hash
    assert a.chain_hash == b.chain_hash


def test_executed_and_rejected_disabled_entries_can_be_ledgered(tmp_path: Path) -> None:
    ledger_path = tmp_path / "demo_exec_ledger.jsonl"
    results = _results()
    executed = next(row for row in results if row.status.value == "EXECUTED_LOCAL_SIMULATION")
    rejected_or_disabled = next(row for row in results if row.status.value in {"REJECTED", "EXECUTION_DISABLED"})
    append_demo_account_execution_entry(
        execution_result=executed,
        source="local_demo",
        metadata={"enrollment_id": "enr_0002"},
        ledger_path=ledger_path,
    )
    append_demo_account_execution_entry(
        execution_result=rejected_or_disabled,
        source="local_demo",
        rejection_reason=rejected_or_disabled.reason,
        metadata={"enrollment_id": "enr_0002"},
        ledger_path=ledger_path,
    )
    rows = read_demo_account_execution_ledger(ledger_path=ledger_path)
    assert len(rows) == 2
    assert rows[0].execution_status == "EXECUTED_LOCAL_SIMULATION"
    assert rows[1].execution_status in {"REJECTED", "EXECUTION_DISABLED"}
