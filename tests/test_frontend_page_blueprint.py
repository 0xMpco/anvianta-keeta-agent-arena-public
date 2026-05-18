from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.dashboard.frontend_page_blueprint import (
    build_frontend_page_blueprint,
    build_frontend_page_blueprint_manifest,
    export_frontend_page_blueprint,
    validate_frontend_page_blueprint,
)


def _pages_by_key():
    blueprint = build_frontend_page_blueprint()
    return {row.page_key: row for row in blueprint.pages}


def test_blueprint_includes_dashboard_overview_page() -> None:
    pages = _pages_by_key()
    assert "dashboard_overview" in pages


def test_blueprint_includes_arena_lobby_page() -> None:
    pages = _pages_by_key()
    assert "arena_lobby" in pages


def test_blueprint_includes_leaderboard_page() -> None:
    pages = _pages_by_key()
    assert "public_leaderboard" in pages


def test_blueprint_includes_agent_profile_page() -> None:
    pages = _pages_by_key()
    assert "agent_profile" in pages


def test_blueprint_includes_proof_anchor_governance_page() -> None:
    pages = _pages_by_key()
    assert "proof_anchor_governance" in pages


def test_proof_page_includes_disabled_submit_cta_guidance() -> None:
    pages = _pages_by_key()
    proof = pages["proof_anchor_governance"]
    page_cta_map = {row.cta_key: row for row in proof.page_ctas}
    assert "submit_proof_anchor_page_level" in page_cta_map
    assert page_cta_map["submit_proof_anchor_page_level"].enabled is False


def test_pages_include_loading_empty_error_states() -> None:
    blueprint = build_frontend_page_blueprint()
    validate_frontend_page_blueprint(blueprint=blueprint)
    for page in blueprint.pages:
        assert page.loading_state.state_key == "loading"
        assert page.empty_state.state_key == "empty"
        assert page.error_state.state_key == "error"


def test_blueprint_hash_deterministic() -> None:
    ts = datetime(2026, 5, 9, 0, 15, 0, tzinfo=UTC)
    a = build_frontend_page_blueprint(generated_at=ts)
    b = build_frontend_page_blueprint(generated_at=ts)
    assert a.blueprint_hash == b.blueprint_hash


def test_blueprint_manifest_hash_deterministic() -> None:
    ts = datetime(2026, 5, 9, 0, 15, 0, tzinfo=UTC)
    blueprint = build_frontend_page_blueprint(generated_at=ts)
    a = build_frontend_page_blueprint_manifest(
        blueprint=blueprint,
        blueprint_path=Path("/tmp/frontend_page_blueprint.json"),
        generated_at=ts,
    )
    b = build_frontend_page_blueprint_manifest(
        blueprint=blueprint,
        blueprint_path=Path("/tmp/frontend_page_blueprint.json"),
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash


def test_export_frontend_page_blueprint_writes_artifacts(tmp_path: Path) -> None:
    built = export_frontend_page_blueprint(
        blueprint_path=tmp_path / "frontend_page_blueprint.json",
        manifest_path=tmp_path / "frontend_page_blueprint_manifest.json",
        generated_at=datetime(2026, 5, 9, 0, 15, 0, tzinfo=UTC),
    )
    assert built.blueprint.schema_version == "agent_arena.frontend_page_blueprint.v1"
    assert built.manifest.schema_version == "agent_arena.frontend_page_blueprint_manifest.v1"
    assert (tmp_path / "frontend_page_blueprint.json").exists()
    assert (tmp_path / "frontend_page_blueprint_manifest.json").exists()
