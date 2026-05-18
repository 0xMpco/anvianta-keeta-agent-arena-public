from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.proof.keeta_set_info_anchor import build_keeta_set_info_anchor_payload
from agent_arena.proof.keeta_set_info_submit_dry_run import (
    build_keeta_set_info_submit_dry_run,
    build_keeta_set_info_submit_dry_run_manifest,
)
from agent_arena.proof.keeta_set_info_submit_planner import build_keeta_set_info_submit_plan
from agent_arena.proof.keeta_set_info_submit_readiness_gate import build_keeta_set_info_submit_readiness_gate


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


def test_review_ready_gate_produces_dry_run_ready() -> None:
    payload = _payload()
    submit_plan = _resolved_plan()
    readiness_gate = build_keeta_set_info_submit_readiness_gate(
        payload=payload,
        submit_plan=submit_plan,
        future_testnet_placeholder_enabled=False,
    )
    assert readiness_gate.status.status == "REVIEW_READY"
    dry_run = build_keeta_set_info_submit_dry_run(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
    )
    assert dry_run.status.status == "DRY_RUN_READY"


def test_testnet_ready_gate_produces_dry_run_ready() -> None:
    payload = _payload()
    submit_plan = _resolved_plan()
    readiness_gate = build_keeta_set_info_submit_readiness_gate(
        payload=payload,
        submit_plan=submit_plan,
        future_testnet_placeholder_enabled=True,
    )
    assert readiness_gate.status.status == "TESTNET_READY"
    dry_run = build_keeta_set_info_submit_dry_run(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
    )
    assert dry_run.status.status == "DRY_RUN_READY"


def test_blocked_gate_produces_blocked_by_readiness_gate() -> None:
    payload = _payload()
    submit_plan = _resolved_plan()
    readiness_gate = build_keeta_set_info_submit_readiness_gate(
        payload=payload,
        submit_plan=submit_plan,
        network_mode_enabled=True,
    )
    assert readiness_gate.status.status == "INVALID_CONFIGURATION"
    dry_run = build_keeta_set_info_submit_dry_run(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
    )
    assert dry_run.status.status == "BLOCKED_BY_READINESS_GATE"


def test_safety_flags_all_true() -> None:
    payload = _payload()
    submit_plan = _resolved_plan()
    readiness_gate = build_keeta_set_info_submit_readiness_gate(payload=payload, submit_plan=submit_plan)
    dry_run = build_keeta_set_info_submit_dry_run(payload=payload, submit_plan=submit_plan, readiness_gate=readiness_gate)
    assert dry_run.no_submit_performed is True
    assert dry_run.no_network_call_performed is True
    assert dry_run.no_blockchain_write_performed is True
    assert dry_run.no_private_key_required is True
    assert dry_run.preview_only is True


def test_future_sdk_method_preview_contains_set_info() -> None:
    payload = _payload()
    submit_plan = _resolved_plan()
    readiness_gate = build_keeta_set_info_submit_readiness_gate(payload=payload, submit_plan=submit_plan)
    dry_run = build_keeta_set_info_submit_dry_run(payload=payload, submit_plan=submit_plan, readiness_gate=readiness_gate)
    assert "setinfo" in dry_run.preview.sdk_method.lower()


def test_dry_run_hash_deterministic() -> None:
    payload = _payload()
    submit_plan = _resolved_plan()
    readiness_gate = build_keeta_set_info_submit_readiness_gate(payload=payload, submit_plan=submit_plan)
    ts = datetime(2026, 5, 8, 23, 59, 0, tzinfo=UTC)
    a = build_keeta_set_info_submit_dry_run(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        generated_at=ts,
    )
    b = build_keeta_set_info_submit_dry_run(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        generated_at=ts,
    )
    assert a.dry_run_hash == b.dry_run_hash


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    payload = _payload()
    submit_plan = _resolved_plan()
    readiness_gate = build_keeta_set_info_submit_readiness_gate(payload=payload, submit_plan=submit_plan)
    ts = datetime(2026, 5, 9, 0, 0, 0, tzinfo=UTC)
    dry_run = build_keeta_set_info_submit_dry_run(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        generated_at=ts,
    )
    a = build_keeta_set_info_submit_dry_run_manifest(
        dry_run=dry_run,
        validation=dry_run.status,
        dry_run_path=tmp_path / "keeta_set_info_submit_dry_run.json",
        generated_at=ts,
    )
    b = build_keeta_set_info_submit_dry_run_manifest(
        dry_run=dry_run,
        validation=dry_run.status,
        dry_run_path=tmp_path / "keeta_set_info_submit_dry_run.json",
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash
