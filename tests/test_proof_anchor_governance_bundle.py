from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.proof.keeta_set_info_anchor import build_keeta_set_info_anchor_payload
from agent_arena.proof.keeta_set_info_submit_approval import build_keeta_set_info_submit_approval_artifact
from agent_arena.proof.keeta_set_info_submit_dry_run import build_keeta_set_info_submit_dry_run
from agent_arena.proof.keeta_set_info_submit_planner import build_keeta_set_info_submit_plan
from agent_arena.proof.keeta_set_info_submit_readiness_gate import build_keeta_set_info_submit_readiness_gate
from agent_arena.proof.proof_anchor_governance_bundle import (
    build_proof_anchor_governance_bundle,
    build_proof_anchor_governance_manifest,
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


def _resolved_stack():
    payload = _payload()
    submit_plan = build_keeta_set_info_submit_plan(
        payload=payload,
        generated_at=datetime(2026, 5, 8, 23, 51, 0, tzinfo=UTC),
        future_sdk_method="UserClient.setInfo(metadata)",
        future_submit_mode="GUARDED_SET_INFO_SUBMIT_V1",
        future_wallet_source="WALLET_SOURCE_PENDING_REVIEW",
    )
    readiness_gate = build_keeta_set_info_submit_readiness_gate(payload=payload, submit_plan=submit_plan)
    dry_run = build_keeta_set_info_submit_dry_run(payload=payload, submit_plan=submit_plan, readiness_gate=readiness_gate)
    approval = build_keeta_set_info_submit_approval_artifact(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
    )
    return payload, submit_plan, readiness_gate, dry_run, approval


def test_bundle_includes_all_krok_hashes() -> None:
    payload, submit_plan, readiness_gate, dry_run, approval = _resolved_stack()
    bundle = build_proof_anchor_governance_bundle(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
    )
    assert bundle.summary.payload_hash.startswith("sha256:")
    assert bundle.summary.submit_plan_hash.startswith("sha256:")
    assert bundle.summary.readiness_gate_hash.startswith("sha256:")
    assert bundle.summary.dry_run_hash.startswith("sha256:")
    assert bundle.summary.approval_artifact_hash.startswith("sha256:")


def test_safety_summary_flags_present_and_true() -> None:
    payload, submit_plan, readiness_gate, dry_run, approval = _resolved_stack()
    bundle = build_proof_anchor_governance_bundle(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
    )
    safety = bundle.safety_summary
    assert safety.no_submit_performed is True
    assert safety.no_network_call_performed is True
    assert safety.no_blockchain_write_performed is True
    assert safety.no_private_key_handling is True
    assert safety.human_approval_required is True


def test_human_approval_required_preserved() -> None:
    payload, submit_plan, readiness_gate, dry_run, approval = _resolved_stack()
    bundle = build_proof_anchor_governance_bundle(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
    )
    assert bundle.summary.human_approval_required is True
    assert bundle.summary.human_approved is False


def test_dry_run_ready_human_unapproved_produces_approval_required() -> None:
    payload, submit_plan, readiness_gate, dry_run, approval = _resolved_stack()
    assert dry_run.status.status == "DRY_RUN_READY"
    assert approval.status.status == "APPROVAL_REQUIRED"
    bundle = build_proof_anchor_governance_bundle(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
    )
    assert bundle.status.status == "APPROVAL_REQUIRED"


def test_blocked_readiness_produces_blocked_bundle() -> None:
    payload = _payload()
    submit_plan = build_keeta_set_info_submit_plan(
        payload=payload,
        future_sdk_method="UserClient.setInfo(metadata)",
        future_submit_mode="GUARDED_SET_INFO_SUBMIT_V1",
        future_wallet_source="WALLET_SOURCE_PENDING_REVIEW",
    )
    readiness_gate = build_keeta_set_info_submit_readiness_gate(
        payload=payload,
        submit_plan=submit_plan,
        network_mode_enabled=True,
    )
    dry_run = build_keeta_set_info_submit_dry_run(payload=payload, submit_plan=submit_plan, readiness_gate=readiness_gate)
    approval = build_keeta_set_info_submit_approval_artifact(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
    )
    bundle = build_proof_anchor_governance_bundle(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
    )
    assert bundle.status.status == "BLOCKED"


def test_governance_bundle_hash_deterministic() -> None:
    payload, submit_plan, readiness_gate, dry_run, approval = _resolved_stack()
    ts = datetime(2026, 5, 9, 0, 3, 0, tzinfo=UTC)
    a = build_proof_anchor_governance_bundle(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
        generated_at=ts,
    )
    b = build_proof_anchor_governance_bundle(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
        generated_at=ts,
    )
    assert a.governance_bundle_hash == b.governance_bundle_hash


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    payload, submit_plan, readiness_gate, dry_run, approval = _resolved_stack()
    ts = datetime(2026, 5, 9, 0, 4, 0, tzinfo=UTC)
    bundle = build_proof_anchor_governance_bundle(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
        generated_at=ts,
    )
    a = build_proof_anchor_governance_manifest(
        bundle=bundle,
        validation=bundle.status,
        bundle_path=tmp_path / "proof_anchor_governance_bundle.json",
        generated_at=ts,
    )
    b = build_proof_anchor_governance_manifest(
        bundle=bundle,
        validation=bundle.status,
        bundle_path=tmp_path / "proof_anchor_governance_bundle.json",
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash
