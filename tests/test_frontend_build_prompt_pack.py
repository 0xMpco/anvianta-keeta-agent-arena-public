from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.dashboard.frontend_build_prompt_pack import (
    build_frontend_build_prompt_manifest,
    build_frontend_build_prompt_pack,
    export_frontend_build_prompt_pack,
    validate_frontend_build_prompt_pack,
)


def _prompts_by_key():
    pack = build_frontend_build_prompt_pack()
    return {row.prompt_key: row for row in pack.prompts}


def test_prompt_pack_includes_all_required_prompts() -> None:
    prompts = _prompts_by_key()
    assert "frontend_project_scaffold" in prompts
    assert "landing_dashboard_overview" in prompts
    assert "arena_lobby_page" in prompts
    assert "public_leaderboard_page" in prompts
    assert "public_agent_profile_page" in prompts
    assert "proof_anchor_governance_page" in prompts
    assert "api_client_data_fetching_layer" in prompts
    assert "ui_component_library_design_tokens" in prompts
    assert "final_integration_qa_pass" in prompts


def test_each_prompt_includes_forbidden_actions() -> None:
    pack = build_frontend_build_prompt_pack()
    required_action = "Do not modify backend API behavior."
    validate_frontend_build_prompt_pack(prompt_pack=pack)
    for row in pack.prompts:
        assert required_action in row.forbidden_actions


def test_proof_prompt_includes_disabled_submit_cta_requirement() -> None:
    prompts = _prompts_by_key()
    proof_prompt = prompts["proof_anchor_governance_page"]
    combined = " ".join(
        [proof_prompt.prompt_text, *proof_prompt.design_system_rules, *proof_prompt.acceptance_criteria.criteria]
    ).lower()
    assert "disabled" in combined
    assert "submit" in combined
    assert "read-only" in combined


def test_api_client_prompt_includes_public_bundle_endpoint() -> None:
    prompts = _prompts_by_key()
    api_prompt = prompts["api_client_data_fetching_layer"]
    assert "/dashboard/public-bundle" in api_prompt.api_endpoints_to_consume


def test_design_token_prompt_references_frontend_design_system_v1() -> None:
    prompts = _prompts_by_key()
    token_prompt = prompts["ui_component_library_design_tokens"]
    references = " ".join([*token_prompt.scope.dependencies, *token_prompt.design_system_rules])
    assert "Frontend Design System v1" in references


def test_prompt_pack_hash_is_deterministic() -> None:
    ts = datetime(2026, 5, 9, 1, 0, 0, tzinfo=UTC)
    a = build_frontend_build_prompt_pack(generated_at=ts)
    b = build_frontend_build_prompt_pack(generated_at=ts)
    assert a.prompt_pack_hash == b.prompt_pack_hash


def test_manifest_hash_is_deterministic() -> None:
    ts = datetime(2026, 5, 9, 1, 0, 0, tzinfo=UTC)
    pack = build_frontend_build_prompt_pack(generated_at=ts)
    a = build_frontend_build_prompt_manifest(
        prompt_pack=pack,
        prompt_pack_path=Path("/tmp/frontend_build_prompt_pack.json"),
        generated_at=ts,
    )
    b = build_frontend_build_prompt_manifest(
        prompt_pack=pack,
        prompt_pack_path=Path("/tmp/frontend_build_prompt_pack.json"),
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash


def test_optional_markdown_export_contains_prompt_titles(tmp_path: Path) -> None:
    prompt_pack_path = tmp_path / "frontend_build_prompt_pack.json"
    manifest_path = tmp_path / "frontend_build_prompt_pack_manifest.json"
    markdown_path = tmp_path / "frontend_build_prompt_pack.md"
    built = export_frontend_build_prompt_pack(
        prompt_pack_path=prompt_pack_path,
        manifest_path=manifest_path,
        markdown_path=markdown_path,
        generated_at=datetime(2026, 5, 9, 1, 0, 0, tzinfo=UTC),
    )
    assert built.prompt_pack.schema_version == "agent_arena.frontend_build_prompt_pack.v1"
    assert built.manifest.schema_version == "agent_arena.frontend_build_prompt_pack_manifest.v1"
    assert markdown_path.exists()
    markdown = markdown_path.read_text(encoding="utf-8")
    assert "Prompt 1: Frontend Project Scaffold" in markdown
    assert "Prompt 9: Final Integration and QA Pass" in markdown
