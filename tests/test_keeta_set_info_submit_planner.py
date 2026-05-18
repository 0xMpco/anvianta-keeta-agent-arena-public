from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.proof.keeta_set_info_anchor import build_keeta_set_info_anchor_payload
from agent_arena.proof.keeta_set_info_submit_planner import (
    DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_PATH,
    build_keeta_set_info_submit_plan,
    build_keeta_set_info_submit_plan_manifest,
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


def test_valid_payload_creates_dry_run_ready_plan() -> None:
    submit_plan = build_keeta_set_info_submit_plan(
        payload=_payload(),
        generated_at=datetime(2026, 5, 8, 23, 52, 0, tzinfo=UTC),
    )
    assert submit_plan.status.status == "DRY_RUN_READY"
    assert submit_plan.status.valid is True
    assert submit_plan.status.dry_run_ready is True
    assert submit_plan.payload_validation.valid is True


def test_invalid_payload_creates_invalid_payload_status() -> None:
    payload = _payload().model_copy(update={"artifact_hash": "not_a_hash"})
    submit_plan = build_keeta_set_info_submit_plan(
        payload=payload,
        generated_at=datetime(2026, 5, 8, 23, 52, 0, tzinfo=UTC),
    )
    assert submit_plan.status.status == "INVALID_PAYLOAD"
    assert submit_plan.status.valid is False
    assert submit_plan.payload_validation.valid is False


def test_safety_flags_all_true() -> None:
    submit_plan = build_keeta_set_info_submit_plan(payload=_payload())
    flags = submit_plan.safety_flags
    assert flags.no_submit_performed is True
    assert flags.local_only is True
    assert flags.no_private_keys is True
    assert flags.dry_run_only is True
    assert flags.no_blockchain_write_performed is True


def test_submit_plan_hash_deterministic() -> None:
    payload = _payload()
    ts = datetime(2026, 5, 8, 23, 53, 0, tzinfo=UTC)
    a = build_keeta_set_info_submit_plan(payload=payload, generated_at=ts)
    b = build_keeta_set_info_submit_plan(payload=payload, generated_at=ts)
    assert a.submit_plan_hash == b.submit_plan_hash


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    payload = _payload()
    ts = datetime(2026, 5, 8, 23, 54, 0, tzinfo=UTC)
    submit_plan = build_keeta_set_info_submit_plan(payload=payload, generated_at=ts)
    a = build_keeta_set_info_submit_plan_manifest(
        submit_plan=submit_plan,
        validation=submit_plan.status,
        submit_plan_path=tmp_path / "keeta_set_info_submit_plan.json",
        generated_at=ts,
    )
    b = build_keeta_set_info_submit_plan_manifest(
        submit_plan=submit_plan,
        validation=submit_plan.status,
        submit_plan_path=tmp_path / "keeta_set_info_submit_plan.json",
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash


def test_estimated_payload_size_populated() -> None:
    submit_plan = build_keeta_set_info_submit_plan(payload=_payload())
    assert submit_plan.preview.estimated_payload_size_bytes > 0
    assert submit_plan.source_payload_size_bytes > 0


def test_required_warnings_included() -> None:
    submit_plan = build_keeta_set_info_submit_plan(payload=_payload())
    assert "No blockchain write performed" in submit_plan.preview.warnings
    assert "Preview only" in submit_plan.preview.warnings
    assert "No blockchain write performed" in submit_plan.status.warnings
    assert "Preview only" in submit_plan.status.warnings


def test_default_artifact_path_contract_stable() -> None:
    assert str(DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_PATH).endswith(
        "/artifacts/keeta_set_info_submit_planner/keeta_set_info_submit_plan.json"
    )
