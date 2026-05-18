from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.dashboard.frontend_design_system import (
    build_frontend_design_system,
    build_frontend_design_system_manifest,
    export_frontend_design_system,
    validate_frontend_design_system,
)


def test_design_system_includes_brand_name_anvianta() -> None:
    design_system = build_frontend_design_system()
    assert design_system.brand_guidance.brand_name == "ANVIANTA"


def test_design_system_includes_tagline() -> None:
    design_system = build_frontend_design_system()
    assert design_system.brand_guidance.tagline == "The Autonomous Agent Arena"


def test_design_system_includes_keeta_hero_requirement() -> None:
    design_system = build_frontend_design_system()
    assert "Built on Keeta Network blockchain" in design_system.brand_guidance.hero_copy_requirements


def test_design_system_dark_mode_first_flag_is_true() -> None:
    design_system = build_frontend_design_system()
    validate_frontend_design_system(design_system=design_system)
    assert design_system.brand_guidance.dark_mode_first is True


def test_design_system_includes_required_color_tokens() -> None:
    design_system = build_frontend_design_system()
    token_keys = {row.token_key for row in design_system.color_tokens}
    assert "bg_primary" in token_keys
    assert "surface_elevated" in token_keys
    assert "accent_primary" in token_keys
    assert "status_positive" in token_keys
    assert "status_warning" in token_keys
    assert "status_danger" in token_keys
    assert "status_neutral" in token_keys


def test_design_system_includes_required_component_styles() -> None:
    design_system = build_frontend_design_system()
    component_keys = {row.component_key for row in design_system.component_styles}
    assert "cards" in component_keys
    assert "buttons" in component_keys
    assert "badges" in component_keys
    assert "tables" in component_keys
    assert "proof_panel" in component_keys


def test_design_system_hash_is_deterministic() -> None:
    ts = datetime(2026, 5, 9, 0, 30, 0, tzinfo=UTC)
    a = build_frontend_design_system(generated_at=ts)
    b = build_frontend_design_system(generated_at=ts)
    assert a.design_system_hash == b.design_system_hash


def test_design_system_manifest_hash_is_deterministic() -> None:
    ts = datetime(2026, 5, 9, 0, 30, 0, tzinfo=UTC)
    design_system = build_frontend_design_system(generated_at=ts)
    a = build_frontend_design_system_manifest(
        design_system=design_system,
        design_system_path=Path("/tmp/frontend_design_system.json"),
        generated_at=ts,
    )
    b = build_frontend_design_system_manifest(
        design_system=design_system,
        design_system_path=Path("/tmp/frontend_design_system.json"),
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash


def test_export_frontend_design_system_writes_artifacts(tmp_path: Path) -> None:
    built = export_frontend_design_system(
        design_system_path=tmp_path / "frontend_design_system.json",
        manifest_path=tmp_path / "frontend_design_system_manifest.json",
        generated_at=datetime(2026, 5, 9, 0, 30, 0, tzinfo=UTC),
    )
    assert built.design_system.schema_version == "agent_arena.frontend_design_system.v1"
    assert built.manifest.schema_version == "agent_arena.frontend_design_system_manifest.v1"
    assert (tmp_path / "frontend_design_system.json").exists()
    assert (tmp_path / "frontend_design_system_manifest.json").exists()
