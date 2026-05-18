from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.dashboard.frontend_api_contract_snapshot import (
    build_frontend_api_contract_manifest,
    build_frontend_api_contract_snapshot,
    export_frontend_api_contract_snapshot,
    validate_frontend_api_contract_snapshot,
)


def test_snapshot_includes_public_bundle_endpoints() -> None:
    snapshot = build_frontend_api_contract_snapshot()
    paths = {row.path for row in snapshot.endpoints}
    assert "/dashboard/public-bundle" in paths
    assert "/dashboard/public-bundle/manifest" in paths


def test_snapshot_includes_proof_anchor_panel_section() -> None:
    snapshot = build_frontend_api_contract_snapshot()
    by_path = {row.path: row for row in snapshot.endpoints}
    panel = by_path["/dashboard/proof-anchor-panel"]
    section_keys = {row.section_key for row in panel.payload_sections}
    assert "governance_checklist" in section_keys


def test_snapshot_includes_public_leaderboard_and_profile_endpoints() -> None:
    snapshot = build_frontend_api_contract_snapshot()
    paths = {row.path for row in snapshot.endpoints}
    assert "/dashboard/public-leaderboard" in paths
    assert "/dashboard/public-agent-profiles" in paths
    assert "/dashboard/public-agent-profiles/{agent_id}" in paths


def test_snapshot_safety_summary_flags_present() -> None:
    snapshot = build_frontend_api_contract_snapshot()
    validate_frontend_api_contract_snapshot(snapshot=snapshot)
    safety = snapshot.safety_summary
    assert safety.local_only is True
    assert safety.read_only_contract is True
    assert safety.no_submit is True
    assert safety.no_network_calls is True
    assert safety.no_blockchain_writes is True
    assert safety.no_private_key_handling is True
    assert safety.no_auth_added is True
    assert safety.no_trading_flow_changes is True


def test_snapshot_hash_is_deterministic() -> None:
    ts = datetime(2026, 5, 8, 23, 59, 0, tzinfo=UTC)
    a = build_frontend_api_contract_snapshot(generated_at=ts)
    b = build_frontend_api_contract_snapshot(generated_at=ts)
    assert a.snapshot_hash == b.snapshot_hash


def test_manifest_hash_is_deterministic() -> None:
    ts = datetime(2026, 5, 8, 23, 59, 0, tzinfo=UTC)
    snapshot = build_frontend_api_contract_snapshot(generated_at=ts)
    a = build_frontend_api_contract_manifest(
        snapshot=snapshot,
        snapshot_path=Path("/tmp/frontend_api_contract_snapshot.json"),
        generated_at=ts,
    )
    b = build_frontend_api_contract_manifest(
        snapshot=snapshot,
        snapshot_path=Path("/tmp/frontend_api_contract_snapshot.json"),
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash


def test_export_frontend_api_contract_snapshot_writes_artifacts(tmp_path: Path) -> None:
    built = export_frontend_api_contract_snapshot(
        snapshot_path=tmp_path / "frontend_api_contract_snapshot.json",
        manifest_path=tmp_path / "frontend_api_contract_snapshot_manifest.json",
        generated_at=datetime(2026, 5, 8, 23, 59, 0, tzinfo=UTC),
    )
    assert built.snapshot.schema_version == "agent_arena.frontend_api_contract_snapshot.v1"
    assert built.manifest.schema_version == "agent_arena.frontend_api_contract_snapshot_manifest.v1"
    assert (tmp_path / "frontend_api_contract_snapshot.json").exists()
    assert (tmp_path / "frontend_api_contract_snapshot_manifest.json").exists()
