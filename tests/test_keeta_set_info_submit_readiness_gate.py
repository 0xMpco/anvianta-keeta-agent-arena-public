from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.proof.keeta_set_info_anchor import build_keeta_set_info_anchor_payload
from agent_arena.proof.keeta_set_info_submit_planner import build_keeta_set_info_submit_plan
from agent_arena.proof.keeta_set_info_submit_readiness_gate import (
    build_keeta_set_info_submit_readiness_gate,
    build_keeta_set_info_submit_readiness_manifest,
)


def _payload():
    return build_keeta_set_info_anchor_payload(
        artifact_type="PUBLIC_DASHBOARD_BUNDLE",
        artifact_hash="sha256:artifact_hash_123",
        artifact_schema_version="agent_arena.public_dashboard_bundle.v1",
        decision_intake_ledger_hash="sha256:decision_intake_hash_123",
        demo_account_execution_ledger_hash="sha256:execution_ledger_hash_123",
        performance_timeline_hash="sha256:timeline_hash_123",
        scorecard_hash="sha256:scorecard_hash_123",
        leaderboard_hash="sha256:leaderboard_hash_123",
        public_dashboard_bundle_hash="sha256:bundle_hash_123",
        generated_at=datetime(2026, 5, 8, 23, 50, 0, tzinfo=UTC),
        previous_anchor_hash="sha256:previous_anchor_hash_123",
    )


def _resolved_plan():
    return build_keeta_set_info_submit_plan(
        payload=_payload(),
        generated_at=datetime(2026, 5, 8, 23, 51, 0, tzinfo=UTC),
        future_sdk_method="UserClient.setInfo(metadata)",
        future_submit_mode="GUARDED_SET_INFO_SUBMIT_V1",
        future_wallet_source="WALLET_SOURCE_PENDING_REVIEW",
    )


def test_valid_planner_produces_review_ready_or_testnet_ready() -> None:
    gate = build_keeta_set_info_submit_readiness_gate(
        payload=_payload(),
        submit_plan=_resolved_plan(),
        generated_at=datetime(2026, 5, 8, 23, 52, 0, tzinfo=UTC),
    )
    assert gate.status.status in {"REVIEW_READY", "TESTNET_READY"}


def test_invalid_payload_produces_blocked() -> None:
    bad_payload = _payload().model_copy(update={"artifact_hash": "not_a_hash"})
    submit_plan = build_keeta_set_info_submit_plan(payload=bad_payload)
    gate = build_keeta_set_info_submit_readiness_gate(payload=bad_payload, submit_plan=submit_plan)
    assert gate.status.status == "BLOCKED"


def test_missing_safety_flags_produces_blocked() -> None:
    submit_plan = _resolved_plan()
    broken_flags = submit_plan.safety_flags.model_copy(update={"no_submit_performed": False})
    broken_plan = submit_plan.model_copy(update={"safety_flags": broken_flags})
    gate = build_keeta_set_info_submit_readiness_gate(payload=_payload(), submit_plan=broken_plan)
    assert gate.status.status == "BLOCKED"


def test_oversized_payload_produces_blocked() -> None:
    gate = build_keeta_set_info_submit_readiness_gate(
        payload=_payload(),
        submit_plan=_resolved_plan(),
        max_payload_size_bytes=100,
    )
    assert gate.status.status == "BLOCKED"


def test_readiness_gate_hash_deterministic() -> None:
    payload = _payload()
    plan = _resolved_plan()
    ts = datetime(2026, 5, 8, 23, 53, 0, tzinfo=UTC)
    a = build_keeta_set_info_submit_readiness_gate(payload=payload, submit_plan=plan, generated_at=ts)
    b = build_keeta_set_info_submit_readiness_gate(payload=payload, submit_plan=plan, generated_at=ts)
    assert a.readiness_gate_hash == b.readiness_gate_hash


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    payload = _payload()
    plan = _resolved_plan()
    ts = datetime(2026, 5, 8, 23, 54, 0, tzinfo=UTC)
    gate = build_keeta_set_info_submit_readiness_gate(payload=payload, submit_plan=plan, generated_at=ts)
    a = build_keeta_set_info_submit_readiness_manifest(
        readiness_gate=gate,
        validation=gate.status,
        readiness_gate_path=tmp_path / "keeta_set_info_submit_readiness_gate.json",
        generated_at=ts,
    )
    b = build_keeta_set_info_submit_readiness_manifest(
        readiness_gate=gate,
        validation=gate.status,
        readiness_gate_path=tmp_path / "keeta_set_info_submit_readiness_gate.json",
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash
