from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.dashboard.proof_anchor_dashboard_panel import (
    build_proof_anchor_dashboard_manifest,
    build_proof_anchor_dashboard_panel,
)
from agent_arena.proof.keeta_set_info_anchor import build_keeta_set_info_anchor_payload
from agent_arena.proof.keeta_set_info_submit_approval import build_keeta_set_info_submit_approval_artifact
from agent_arena.proof.keeta_set_info_submit_dry_run import build_keeta_set_info_submit_dry_run
from agent_arena.proof.keeta_set_info_submit_planner import build_keeta_set_info_submit_plan
from agent_arena.proof.keeta_set_info_submit_readiness_gate import build_keeta_set_info_submit_readiness_gate
from agent_arena.proof.proof_anchor_governance_bundle import build_proof_anchor_governance_bundle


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


def _resolved_governance_bundle():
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
    return build_proof_anchor_governance_bundle(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
    )


def test_panel_includes_governance_status_and_hashes() -> None:
    bundle = _resolved_governance_bundle()
    panel = build_proof_anchor_dashboard_panel(governance_bundle=bundle)

    assert panel.status.governance_status == bundle.status.status
    assert panel.anchor_payload_hash == bundle.summary.payload_hash
    assert panel.metadata_hash == bundle.summary.metadata_hash
    assert panel.submit_plan_hash == bundle.summary.submit_plan_hash
    assert panel.readiness_status == bundle.summary.readiness_status
    assert panel.dry_run_status == bundle.summary.dry_run_status
    assert panel.approval_status == bundle.summary.approval_status
    assert panel.human_approval_required is True


def test_panel_includes_safety_flags_and_checklist_rows() -> None:
    bundle = _resolved_governance_bundle()
    panel = build_proof_anchor_dashboard_panel(governance_bundle=bundle)

    assert panel.safety_flags_summary
    assert {row.flag_key for row in panel.safety_flags_summary} >= {
        "no_submit_performed",
        "no_network_call_performed",
        "no_blockchain_write_performed",
        "no_private_key_handling",
        "human_approval_required",
    }
    assert panel.checklist_rows


def test_approval_required_maps_to_needs_human_review() -> None:
    bundle = _resolved_governance_bundle()
    assert bundle.status.status == "APPROVAL_REQUIRED"

    panel = build_proof_anchor_dashboard_panel(governance_bundle=bundle)
    assert panel.status.ui_status == "NEEDS_HUMAN_REVIEW"


def test_blocked_maps_to_blocked() -> None:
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
    blocked_bundle = build_proof_anchor_governance_bundle(
        payload=payload,
        submit_plan=submit_plan,
        readiness_gate=readiness_gate,
        dry_run=dry_run,
        approval_artifact=approval,
    )
    assert blocked_bundle.status.status == "BLOCKED"

    panel = build_proof_anchor_dashboard_panel(governance_bundle=blocked_bundle)
    assert panel.status.ui_status == "BLOCKED"


def test_panel_hash_deterministic() -> None:
    bundle = _resolved_governance_bundle()
    ts = datetime(2026, 5, 9, 0, 5, 0, tzinfo=UTC)

    a = build_proof_anchor_dashboard_panel(governance_bundle=bundle, generated_at=ts)
    b = build_proof_anchor_dashboard_panel(governance_bundle=bundle, generated_at=ts)
    assert a.panel_hash == b.panel_hash


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    bundle = _resolved_governance_bundle()
    ts = datetime(2026, 5, 9, 0, 6, 0, tzinfo=UTC)

    panel = build_proof_anchor_dashboard_panel(governance_bundle=bundle, generated_at=ts)
    a = build_proof_anchor_dashboard_manifest(
        panel=panel,
        validation=panel.status,
        panel_path=tmp_path / "proof_anchor_dashboard_panel.json",
        generated_at=ts,
    )
    b = build_proof_anchor_dashboard_manifest(
        panel=panel,
        validation=panel.status,
        panel_path=tmp_path / "proof_anchor_dashboard_panel.json",
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash
