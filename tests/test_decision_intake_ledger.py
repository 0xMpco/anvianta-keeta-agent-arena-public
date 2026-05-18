from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.agent_decision_submission_v1 import AgentDecisionSubmissionRequestV1
from agent_arena.contracts.agent_registration_v1 import AgentRegistrationSnapshotV1, ArenaTypeV1
from agent_arena.registration.agent_decision_submission import submit_agent_decision
from agent_arena.registration.decision_intake_ledger import (
    append_decision_intake_entry,
    build_decision_intake_manifest,
    read_decision_intake_ledger,
    validate_decision_intake_ledger,
)
from scripts.run_agent_registration_demo import run_agent_registration_demo


def _state() -> tuple[dict, dict]:
    payload = run_agent_registration_demo()
    snapshot = AgentRegistrationSnapshotV1.model_validate(payload["snapshot"])
    agents_by_id = {agent.agent_id: agent for agent in snapshot.agents}
    enrollments_by_id = {row.enrollment_id: row for row in snapshot.enrollments}
    return agents_by_id, enrollments_by_id


def _submit(
    *,
    decision_id: str,
    agent_id: str = "agent_openclaw_demo",
    arena_type: ArenaTypeV1 = ArenaTypeV1.SIGNAL_ARENA_V1,
    enrollment_id: str = "enr_0001",
    action: str = "BUY",
    created_at: datetime,
):
    agents_by_id, enrollments_by_id = _state()
    req = AgentDecisionSubmissionRequestV1(
        agent_id=agent_id,
        arena_type=arena_type,
        enrollment_id=enrollment_id,
        decision_id=decision_id,
        decision_timestamp=created_at,
        decision_payload={"action": action},
        protocol_version="v1",
        demo_session_ref=f"demo_session_{agent_id}_v1",
    )
    return submit_agent_decision(
        request=req,
        agents_by_id=agents_by_id,
        enrollments_by_id=enrollments_by_id,
        created_at=created_at,
    )


def test_append_first_ledger_entry(tmp_path: Path) -> None:
    ledger_path = tmp_path / "decision_intake_ledger.jsonl"
    response = _submit(decision_id="ledger_first_001", created_at=datetime(2026, 5, 8, 12, 0, 1, tzinfo=UTC))
    write_result = append_decision_intake_entry(
        submission_record=response.record,
        source="local_demo",
        created_at=response.record.created_at,
        ledger_path=ledger_path,
    )
    assert write_result.entry_count == 1
    assert write_result.ledger_entry.sequence_number == 1
    assert write_result.ledger_entry.previous_entry_hash is None


def test_append_multiple_entries_sequence_and_previous_hash(tmp_path: Path) -> None:
    ledger_path = tmp_path / "decision_intake_ledger.jsonl"
    first = _submit(decision_id="ledger_seq_001", created_at=datetime(2026, 5, 8, 12, 1, 0, tzinfo=UTC))
    second = _submit(decision_id="ledger_seq_002", created_at=datetime(2026, 5, 8, 12, 1, 1, tzinfo=UTC))
    w1 = append_decision_intake_entry(submission_record=first.record, source="local_demo", ledger_path=ledger_path)
    w2 = append_decision_intake_entry(submission_record=second.record, source="local_demo", ledger_path=ledger_path)
    assert w1.ledger_entry.sequence_number == 1
    assert w2.ledger_entry.sequence_number == 2
    assert w2.ledger_entry.previous_entry_hash == w1.ledger_entry.entry_hash


def test_validation_passes_on_valid_chain(tmp_path: Path) -> None:
    ledger_path = tmp_path / "decision_intake_ledger.jsonl"
    for idx in range(1, 4):
        response = _submit(
            decision_id=f"ledger_valid_{idx:03d}",
            created_at=datetime(2026, 5, 8, 12, 2, idx, tzinfo=UTC),
        )
        append_decision_intake_entry(submission_record=response.record, source="local_demo", ledger_path=ledger_path)
    validation = validate_decision_intake_ledger(ledger_path=ledger_path)
    assert validation.chain_ok is True
    assert validation.entry_count == 3
    assert validation.errors == []


def test_validation_fails_on_broken_chain(tmp_path: Path) -> None:
    ledger_path = tmp_path / "decision_intake_ledger.jsonl"
    for idx in range(1, 3):
        response = _submit(
            decision_id=f"ledger_broken_{idx:03d}",
            created_at=datetime(2026, 5, 8, 12, 3, idx, tzinfo=UTC),
        )
        append_decision_intake_entry(submission_record=response.record, source="local_demo", ledger_path=ledger_path)

    raw_lines = [line for line in ledger_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    second = json.loads(raw_lines[1])
    second["previous_entry_hash"] = "sha256:broken_chain_hash"
    raw_lines[1] = json.dumps(second, sort_keys=True, ensure_ascii=True)
    ledger_path.write_text("\n".join(raw_lines) + "\n", encoding="utf-8")

    validation = validate_decision_intake_ledger(ledger_path=ledger_path)
    assert validation.chain_ok is False
    assert any("previous hash mismatch" in err for err in validation.errors)


def test_manifest_count_and_hash_are_deterministic(tmp_path: Path) -> None:
    ledger_path = tmp_path / "decision_intake_ledger.jsonl"
    manifest_path_a = tmp_path / "manifest_a.json"
    manifest_path_b = tmp_path / "manifest_b.json"

    first = _submit(decision_id="ledger_manifest_001", created_at=datetime(2026, 5, 8, 12, 4, 1, tzinfo=UTC))
    second = _submit(decision_id="ledger_manifest_002", created_at=datetime(2026, 5, 8, 12, 4, 2, tzinfo=UTC))
    append_decision_intake_entry(submission_record=first.record, source="local_demo", ledger_path=ledger_path)
    append_decision_intake_entry(submission_record=second.record, source="local_demo", ledger_path=ledger_path)

    generated_at = datetime(2026, 5, 8, 12, 4, 30, tzinfo=UTC)
    manifest_a = build_decision_intake_manifest(
        ledger_path=ledger_path,
        manifest_path=manifest_path_a,
        generated_at=generated_at,
    )
    manifest_b = build_decision_intake_manifest(
        ledger_path=ledger_path,
        manifest_path=manifest_path_b,
        generated_at=generated_at,
    )
    assert manifest_a.entry_count == 2
    assert manifest_a.chain_hash == manifest_b.chain_hash
    assert manifest_a.manifest_hash == manifest_b.manifest_hash
    assert manifest_a.ledger_file_hash == manifest_b.ledger_file_hash


def test_accepted_and_rejected_submissions_both_ledgered(tmp_path: Path) -> None:
    ledger_path = tmp_path / "decision_intake_ledger.jsonl"
    accepted = _submit(
        decision_id="ledger_accept_001",
        action="BUY",
        created_at=datetime(2026, 5, 8, 12, 5, 1, tzinfo=UTC),
    )
    rejected = _submit(
        decision_id="ledger_reject_001",
        action="OPEN_LONG",
        created_at=datetime(2026, 5, 8, 12, 5, 2, tzinfo=UTC),
    )
    append_decision_intake_entry(submission_record=accepted.record, source="local_demo", ledger_path=ledger_path)
    append_decision_intake_entry(
        submission_record=rejected.record,
        source="local_demo",
        rejection_reason=(rejected.validation_errors[0].message if rejected.validation_errors else None),
        ledger_path=ledger_path,
    )
    rows = read_decision_intake_ledger(ledger_path=ledger_path)
    assert len(rows) == 2
    assert rows[0].submission_status.value == "ACCEPTED"
    assert rows[1].submission_status.value == "REJECTED"
    assert rows[1].rejection_reason is not None
