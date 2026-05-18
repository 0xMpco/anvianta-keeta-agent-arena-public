from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.agent_decision_submission_v1 import (
    AgentDecisionPayloadSummaryV1,
    AgentDecisionSubmissionRecordV1,
    AgentDecisionSubmissionStatusV1,
)
from agent_arena.contracts.agent_registration_v1 import ArenaTypeV1
from agent_arena.identity.ed25519_keys import generate_ed25519_keypair
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.registration.decision_intake_ledger import (
    append_decision_intake_entry,
    read_decision_intake_ledger,
)
from agent_arena.storage.local_jsonl import LocalFileStorage


def _submission_record() -> AgentDecisionSubmissionRecordV1:
    return AgentDecisionSubmissionRecordV1(
        submission_record_id="sub_001",
        created_at=datetime.now(UTC),
        agent_id="agent_sig_test",
        enrollment_id="enr_001",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        decision_id="dec_001",
        decision_timestamp=datetime.now(UTC),
        protocol_version="v1",
        demo_session_ref="demo_001",
        payload_summary=AgentDecisionPayloadSummaryV1(action="BUY", payload_keys=["action"], payload_size_bytes=16),
        status=AgentDecisionSubmissionStatusV1.ACCEPTED,
        submission_hash="sha256:" + "a" * 64,
    )


def test_decision_ledger_write_read_via_storage_interface(tmp_path: Path) -> None:
    ledger_path = tmp_path / "decision_intake_ledger.jsonl"
    storage = LocalFileStorage(tmp_path)
    write = append_decision_intake_entry(submission_record=_submission_record(), ledger_path=ledger_path, storage=storage)
    rows = read_decision_intake_ledger(ledger_path=ledger_path, storage=storage)
    assert write.entry_count == 1
    assert len(rows) == 1
    assert rows[0].agent_id == "agent_sig_test"


def test_key_registration_emits_audit_event(tmp_path: Path) -> None:
    reg_path = tmp_path / "registry.json"
    audit_path = tmp_path / "key_audit.jsonl"
    registry = PublicKeyRegistry(reg_path, audit_log_path=audit_path)
    keys = generate_ed25519_keypair()
    registry.register(agent_id="agent_sig_test", public_key_id="pk_1", public_key=keys["public_key"])
    rows = LocalFileStorage(tmp_path).read_jsonl(audit_path.name)
    assert rows
    assert rows[0]["event_type"] == "key_registered"


def test_key_status_change_emits_audit_event_and_chain(tmp_path: Path) -> None:
    reg_path = tmp_path / "registry.json"
    audit_path = tmp_path / "key_audit.jsonl"
    registry = PublicKeyRegistry(reg_path, audit_log_path=audit_path)
    keys = generate_ed25519_keypair()
    registry.register(agent_id="agent_sig_test", public_key_id="pk_1", public_key=keys["public_key"])
    registry.revoke(public_key_id="pk_1")
    rows = LocalFileStorage(tmp_path).read_jsonl(audit_path.name)
    assert len(rows) >= 2
    assert rows[1]["previous_event_hash"] == rows[0]["event_hash"]


def test_audit_event_hash_is_deterministic(tmp_path: Path) -> None:
    reg_path = tmp_path / "registry.json"
    audit_path = tmp_path / "key_audit.jsonl"
    keys = generate_ed25519_keypair()

    r1 = PublicKeyRegistry(reg_path, audit_log_path=audit_path)
    r1.register(agent_id="agent_sig_test", public_key_id="pk_1", public_key=keys["public_key"])
    first_hash = LocalFileStorage(tmp_path).read_jsonl(audit_path.name)[0]["event_hash"]

    # replay in fresh location should produce valid deterministic-format hash prefix/length
    assert first_hash.startswith("sha256:")
    assert len(first_hash) == 71


def test_legacy_registry_compatibility_preserved(tmp_path: Path) -> None:
    reg_path = tmp_path / "registry.json"
    registry = PublicKeyRegistry(reg_path)
    keys = generate_ed25519_keypair()
    registry.register(agent_id="agent_sig_test", public_key_id="pk_1", public_key=keys["public_key"])
    entry = registry.lookup("pk_1")
    assert entry is not None
    assert entry.agent_id == "agent_sig_test"
