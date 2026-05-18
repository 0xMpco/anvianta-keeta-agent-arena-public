from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.proof.keeta_set_info_anchor import build_keeta_set_info_anchor_payload
from agent_arena.proof.keeta_set_info_submit_approval import (
    build_keeta_set_info_submit_approval_artifact,
    build_keeta_set_info_submit_approval_manifest,
)
from agent_arena.proof.keeta_set_info_submit_dry_run import build_keeta_set_info_submit_dry_run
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


def _ready_stack():
    payload = _payload()
    submit_plan = _resolved_plan()
    readiness_gate = build_keeta_set_info_submit_readiness_gate(payload=payload, submit_plan=submit_plan)
    dry_run = build_keeta_set_info_submit_dry_run(payload=payload, submit_plan=submit_plan, readiness_gate=readiness_gate)
    return payload, submit_plan, readiness_gate, dry_run


def test_approval_artifact_includes_all_required_hashes() -> None:
    payload, submit_plan, readiness_gate, dry_run = _ready_stack()
    artifact = build_keeta_set_info_submit_approval_artifact(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
    )
    assert artifact.payload_hash.startswith("sha256:")
    assert artifact.metadata_hash.startswith("sha256:")
    assert artifact.submit_plan_hash.startswith("sha256:")
    assert artifact.readiness_gate_hash.startswith("sha256:")
    assert artifact.dry_run_hash.startswith("sha256:")


def test_human_approval_flags_default_to_required_false_approved() -> None:
    payload, submit_plan, readiness_gate, dry_run = _ready_stack()
    artifact = build_keeta_set_info_submit_approval_artifact(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
    )
    assert artifact.human_approval_required is True
    assert artifact.human_approved is False


def test_no_submit_performed_true() -> None:
    payload, submit_plan, readiness_gate, dry_run = _ready_stack()
    artifact = build_keeta_set_info_submit_approval_artifact(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
    )
    assert artifact.no_submit_performed is True


def test_blocked_readiness_creates_blocked_status() -> None:
    payload = _payload()
    submit_plan = _resolved_plan()
    readiness_gate = build_keeta_set_info_submit_readiness_gate(
        payload=payload,
        submit_plan=submit_plan,
        network_mode_enabled=True,
    )
    dry_run = build_keeta_set_info_submit_dry_run(payload=payload, submit_plan=submit_plan, readiness_gate=readiness_gate)
    artifact = build_keeta_set_info_submit_approval_artifact(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
    )
    assert artifact.status.status in {"BLOCKED", "NOT_READY"}


def test_dry_run_ready_creates_approval_required() -> None:
    payload, submit_plan, readiness_gate, dry_run = _ready_stack()
    assert dry_run.status.status == "DRY_RUN_READY"
    artifact = build_keeta_set_info_submit_approval_artifact(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
    )
    assert artifact.status.status == "APPROVAL_REQUIRED"


def test_approval_artifact_hash_deterministic() -> None:
    payload, submit_plan, readiness_gate, dry_run = _ready_stack()
    ts = datetime(2026, 5, 9, 0, 1, 0, tzinfo=UTC)
    a = build_keeta_set_info_submit_approval_artifact(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        generated_at=ts,
    )
    b = build_keeta_set_info_submit_approval_artifact(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        generated_at=ts,
    )
    assert a.approval_artifact_hash == b.approval_artifact_hash


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    payload, submit_plan, readiness_gate, dry_run = _ready_stack()
    ts = datetime(2026, 5, 9, 0, 2, 0, tzinfo=UTC)
    artifact = build_keeta_set_info_submit_approval_artifact(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        generated_at=ts,
    )
    a = build_keeta_set_info_submit_approval_manifest(
        artifact=artifact,
        validation=artifact.status,
        artifact_path=tmp_path / "keeta_set_info_submit_approval_artifact.json",
        generated_at=ts,
    )
    b = build_keeta_set_info_submit_approval_manifest(
        artifact=artifact,
        validation=artifact.status,
        artifact_path=tmp_path / "keeta_set_info_submit_approval_artifact.json",
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash
