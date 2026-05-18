from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.frontend_build_prompt_pack_v1 import (
    FrontendBuildPromptAcceptanceCriteriaV1,
    FrontendBuildPromptBuildResultV1,
    FrontendBuildPromptManifestV1,
    FrontendBuildPromptPackV1,
    FrontendBuildPromptScopeV1,
    FrontendBuildPromptV1,
)
from agent_arena.dashboard.frontend_api_contract_snapshot import DEFAULT_FRONTEND_API_CONTRACT_SNAPSHOT_PATH
from agent_arena.dashboard.frontend_design_system import DEFAULT_FRONTEND_DESIGN_SYSTEM_PATH
from agent_arena.dashboard.frontend_page_blueprint import DEFAULT_FRONTEND_PAGE_BLUEPRINT_PATH
from agent_arena.kernel.artifact_hashing import canonical_json_hash


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FRONTEND_BUILD_PROMPT_PACK_PATH = (
    ROOT / "artifacts" / "frontend_build_prompt_pack" / "frontend_build_prompt_pack.json"
)
DEFAULT_FRONTEND_BUILD_PROMPT_PACK_MANIFEST_PATH = (
    ROOT / "artifacts" / "frontend_build_prompt_pack" / "frontend_build_prompt_pack_manifest.json"
)
DEFAULT_FRONTEND_BUILD_PROMPT_PACK_MARKDOWN_PATH = (
    ROOT / "artifacts" / "frontend_build_prompt_pack" / "frontend_build_prompt_pack.md"
)
DEFAULT_FRONTEND_BUILD_PROMPT_PACK_GENERATED_AT = datetime(2026, 5, 9, 1, 0, 0, tzinfo=UTC)


def _common_forbidden_actions() -> list[str]:
    return [
        "Do not add auth, payments, wallets, live trading, blockchain submit, or private key logic.",
        "Do not change backend contracts.",
        "Do not modify backend API behavior.",
        "Do not create submit buttons that perform real actions.",
        "Proof submit CTAs must remain disabled/read-only.",
    ]


def _prompt(
    *,
    prompt_key: str,
    title: str,
    recommended_model_level: str,
    scope_summary: str,
    target_routes_or_surfaces: list[str],
    dependencies: list[str],
    create_or_edit_areas: list[str],
    execution_order: int,
    api_endpoints_to_consume: list[str],
    design_system_rules: list[str],
    criteria: list[str],
    test_and_check_instructions: list[str],
    prompt_text: str,
) -> FrontendBuildPromptV1:
    return FrontendBuildPromptV1(
        prompt_key=prompt_key,
        title=title,
        recommended_model_level=recommended_model_level,
        scope=FrontendBuildPromptScopeV1(
            scope_summary=scope_summary,
            target_routes_or_surfaces=target_routes_or_surfaces,
            dependencies=dependencies,
            create_or_edit_areas=create_or_edit_areas,
            execution_order=execution_order,
        ),
        create_or_edit_areas=create_or_edit_areas,
        api_endpoints_to_consume=api_endpoints_to_consume,
        design_system_rules=design_system_rules,
        forbidden_actions=_common_forbidden_actions(),
        acceptance_criteria=FrontendBuildPromptAcceptanceCriteriaV1(
            criteria=criteria,
            test_and_check_instructions=test_and_check_instructions,
        ),
        prompt_text=prompt_text,
    )


def _build_prompts() -> list[FrontendBuildPromptV1]:
    return [
        _prompt(
            prompt_key="frontend_project_scaffold",
            title="Prompt 1: Frontend Project Scaffold",
            recommended_model_level="GPT-5.3-Codex normal",
            scope_summary="Create initial frontend project scaffolding and folder architecture only, aligned to API/page/design contracts.",
            target_routes_or_surfaces=["global scaffold", "routing shell", "project structure"],
            dependencies=[
                "Krok 45 Frontend API Contract Snapshot v1",
                "Krok 46 Frontend Page Blueprint v1",
                "Krok 47 Frontend Design System Spec v1",
            ],
            create_or_edit_areas=[
                "frontend app root folders",
                "route skeletons",
                "shared config and lint/test scripts",
                "environment + local API base URL config",
            ],
            execution_order=1,
            api_endpoints_to_consume=["/dashboard/public-bundle", "/dashboard/frontend-page-blueprint"],
            design_system_rules=[
                "Dark-mode first by default.",
                "Honor ANVIANTA brand and tagline metadata.",
                "Reserve hero line: Built on Keeta Network blockchain.",
            ],
            criteria=[
                "Project structure maps directly to blueprint routes.",
                "No backend mutation logic or submit logic exists.",
                "Read-only API layer stubs are ready for page prompts.",
            ],
            test_and_check_instructions=[
                "Verify route skeletons exist for all blueprint routes.",
                "Run local typecheck/lint and ensure no blocking scaffold errors.",
                "Confirm no submit endpoint or mutation client exists.",
            ],
            prompt_text=(
                "Build a frontend scaffold for ANVIANTA using the existing backend read-only contracts. "
                "Use the page blueprint route map as the source of truth, and keep implementation mutation-free."
            ),
        ),
        _prompt(
            prompt_key="landing_dashboard_overview",
            title="Prompt 2: Landing / Dashboard Overview",
            recommended_model_level="GPT-5.3-Codex normal (or stronger design model for visual polish)",
            scope_summary="Implement landing and dashboard overview composition using public bundle as the primary payload.",
            target_routes_or_surfaces=["/", "dashboard overview modules"],
            dependencies=["Prompt 1 scaffold", "Krok 45/46/47 contracts"],
            create_or_edit_areas=[
                "landing page shell",
                "overview KPI strip",
                "summary cards",
                "global safety banner",
            ],
            execution_order=2,
            api_endpoints_to_consume=["/dashboard/public-bundle", "/dashboard/public-bundle/manifest"],
            design_system_rules=[
                "Use design tokens from Frontend Design System v1 only.",
                "Prioritize hierarchy: hero, safety banner, KPI strip, then dense data.",
                "Hero copy must include: Built on Keeta Network blockchain.",
            ],
            criteria=[
                "Landing reads from public bundle without backend contract drift.",
                "Safety banner clearly states read-only/no-submit context.",
                "No real-action submit controls are added.",
            ],
            test_and_check_instructions=[
                "Validate loading, empty, error, ready states per blueprint.",
                "Check key contrast against dark primary background.",
                "Ensure endpoint usage is read-only GET only.",
            ],
            prompt_text=(
                "Implement the landing/dashboard overview page with strong ANVIANTA brand expression and deterministic data rendering "
                "from /dashboard/public-bundle. Keep all controls non-mutating."
            ),
        ),
        _prompt(
            prompt_key="arena_lobby_page",
            title="Prompt 3: Arena Lobby Page",
            recommended_model_level="GPT-5.3-Codex normal",
            scope_summary="Build Arena Lobby page with card layout, roster context, and disabled enrollment mutation controls.",
            target_routes_or_surfaces=["/arena-lobby"],
            dependencies=["Prompt 1 scaffold", "Prompt 2 shared layout primitives"],
            create_or_edit_areas=[
                "arena lobby page",
                "arena card grid",
                "enrollment snapshot module",
                "lobby disclaimers",
            ],
            execution_order=3,
            api_endpoints_to_consume=["/dashboard/arena-lobby", "/dashboard/public-bundle"],
            design_system_rules=[
                "Use card/table/badge style rules from Design System v1.",
                "Keep elevated surfaces restrained and protocol-like (not meme aesthetic).",
                "Disabled CTA style must be explicit and explanatory.",
            ],
            criteria=[
                "Arena cards render from /dashboard/arena-lobby data only.",
                "Any join/enroll CTA remains disabled/read-only.",
                "Page copy preserves local-only safety constraints.",
            ],
            test_and_check_instructions=[
                "Verify card and badge rendering in loading/empty/error states.",
                "Ensure disabled CTA includes reason text.",
                "Confirm there is no mutation request path for lobby actions.",
            ],
            prompt_text=(
                "Implement Arena Lobby as a read-only operational overview page, including clear disclaimers and disabled mutation CTAs."
            ),
        ),
        _prompt(
            prompt_key="public_leaderboard_page",
            title="Prompt 4: Public Leaderboard Page",
            recommended_model_level="GPT-5.3-Codex normal",
            scope_summary="Implement deterministic leaderboard table/page based on ranked read-only payloads.",
            target_routes_or_surfaces=["/leaderboard"],
            dependencies=["Prompt 1 scaffold", "Prompt 2 base layout + table primitives"],
            create_or_edit_areas=[
                "leaderboard page",
                "table rows and rank cells",
                "badge legend",
                "manifest/hash diagnostics (optional panel)",
            ],
            execution_order=4,
            api_endpoints_to_consume=["/dashboard/public-leaderboard", "/dashboard/public-leaderboard/manifest"],
            design_system_rules=[
                "Use tables/status indicators tokens from Design System v1.",
                "Prioritize readability and contrast over decorative noise.",
                "Maintain stable rank-first hierarchy.",
            ],
            criteria=[
                "Rows map directly to leaderboard entry order from API.",
                "No optimistic updates or client-side mutation behavior.",
                "Badges and status indicators match deterministic status styles.",
            ],
            test_and_check_instructions=[
                "Verify sorting/ordering remains consistent with API payload order.",
                "Check table responsiveness and pinned key columns.",
                "Ensure no action triggers backend writes.",
            ],
            prompt_text=(
                "Implement public leaderboard UI with institutional clarity, strict payload fidelity, and no mutation behavior."
            ),
        ),
        _prompt(
            prompt_key="public_agent_profile_page",
            title="Prompt 5: Public Agent Profile Page",
            recommended_model_level="GPT-5.3-Codex normal",
            scope_summary="Build route-driven agent profile page with identity, metrics, and timeline context from read-only endpoints.",
            target_routes_or_surfaces=["/agents/{agent_id}"],
            dependencies=["Prompt 1 scaffold", "Prompt 4 table/list primitives"],
            create_or_edit_areas=[
                "agent profile route",
                "profile header module",
                "metrics and timeline panels",
                "not-found handling",
            ],
            execution_order=5,
            api_endpoints_to_consume=[
                "/dashboard/public-agent-profiles/{agent_id}",
                "/dashboard/public-agent-profiles",
            ],
            design_system_rules=[
                "Use agent_profile component style and typography hierarchy from Design System v1.",
                "Treat hashes/IDs with code typography token.",
                "Keep profile page calm, minimal, and information-dense.",
            ],
            criteria=[
                "Route parameter drives single-profile fetch logic.",
                "Unknown agent route shows clear non-destructive not-found state.",
                "No private or operator-only action controls are introduced.",
            ],
            test_and_check_instructions=[
                "Verify agent route loads correct profile and timeline blocks.",
                "Test not-found path and error-state copy.",
                "Ensure no submit or mutation actions exist on profile page.",
            ],
            prompt_text=(
                "Implement public agent profile page with deterministic route data binding and protocol-grade information presentation."
            ),
        ),
        _prompt(
            prompt_key="proof_anchor_governance_page",
            title="Prompt 6: Proof Anchor Governance Panel/Page",
            recommended_model_level="GPT-5.3-Codex reasoning/high",
            scope_summary="Implement read-only proof governance page with checklist/status and explicitly disabled submit controls.",
            target_routes_or_surfaces=["/proof-anchor-governance", "proof panel module"],
            dependencies=["Prompt 1 scaffold", "Prompt 2 safety banner patterns"],
            create_or_edit_areas=[
                "proof governance page",
                "status header",
                "checklist table",
                "disabled submit CTA module",
            ],
            execution_order=6,
            api_endpoints_to_consume=["/dashboard/proof-anchor-panel", "/dashboard/proof-anchor-panel/manifest"],
            design_system_rules=[
                "Use proof_panel and disabled_safety_cta component rules from Design System v1.",
                "Highlight status semantics using positive/warning/danger/neutral styles.",
                "Disabled submit CTA must be visible with explicit no-submit rationale.",
            ],
            criteria=[
                "Proof panel remains fully read-only with no submit mutations.",
                "Submit CTA is disabled/read-only and never triggers network or blockchain action.",
                "Safety copy includes no submit, no network call, no blockchain write, no private key handling.",
            ],
            test_and_check_instructions=[
                "Verify disabled submit CTA state cannot be bypassed by normal UI interactions.",
                "Validate checklist rendering order is deterministic.",
                "Confirm API usage is GET-only and no write client is referenced.",
            ],
            prompt_text=(
                "Implement proof anchor governance UI as a strict read-only surface with a disabled submit CTA and explicit safety messaging."
            ),
        ),
        _prompt(
            prompt_key="api_client_data_fetching_layer",
            title="Prompt 7: API Client + Data Fetching Layer",
            recommended_model_level="GPT-5.3-Codex normal",
            scope_summary="Implement typed read-only API client/data-fetching adapters covering contract endpoints used by all pages.",
            target_routes_or_surfaces=["shared API client", "data hooks/services"],
            dependencies=["Prompt 1 scaffold", "Krok 45 API contract snapshot"],
            create_or_edit_areas=[
                "typed endpoint client modules",
                "request/response guards",
                "loading/error state helpers",
                "manifest/hash poll helpers",
            ],
            execution_order=7,
            api_endpoints_to_consume=[
                "/dashboard/public-bundle",
                "/dashboard/public-bundle/manifest",
                "/dashboard/public-leaderboard",
                "/dashboard/public-agent-profiles/{agent_id}",
                "/dashboard/proof-anchor-panel",
            ],
            design_system_rules=[
                "Data layer must preserve deterministic ordering and hashes from backend payloads.",
                "Expose explicit read-only method names and avoid write semantics.",
            ],
            criteria=[
                "Client supports all required GET endpoints used by prompt pack pages.",
                "Error mapping supports loading/empty/error/ready UI states.",
                "No mutation helpers, auth clients, or submit wrappers are introduced.",
            ],
            test_and_check_instructions=[
                "Add endpoint contract smoke tests against local API fixtures/mocks.",
                "Verify /dashboard/public-bundle integration path is first-class and typed.",
                "Ensure no POST/PUT/PATCH/DELETE client methods are used for frontend pack scope.",
            ],
            prompt_text=(
                "Build a deterministic read-only API client and data-fetching layer for ANVIANTA pages using Krok 45 endpoint contracts."
            ),
        ),
        _prompt(
            prompt_key="ui_component_library_design_tokens",
            title="Prompt 8: UI Component Library / Design Tokens",
            recommended_model_level="GPT-5.3-Codex normal",
            scope_summary="Implement reusable UI primitives and token wiring based on Frontend Design System v1.",
            target_routes_or_surfaces=["shared UI primitives", "design token definitions"],
            dependencies=["Prompt 1 scaffold", "Krok 47 Frontend Design System Spec v1"],
            create_or_edit_areas=[
                "token definitions and theme layer",
                "card/button/badge/table primitives",
                "status indicator components",
                "disabled safety CTA primitive",
            ],
            execution_order=8,
            api_endpoints_to_consume=[],
            design_system_rules=[
                "Must explicitly follow Frontend Design System v1 token names and component keys.",
                "Dark-mode first behavior is required.",
                "Hero text treatment must support: Built on Keeta Network blockchain.",
            ],
            criteria=[
                "Shared primitives match component style keys from Design System v1.",
                "Status styles map exactly to positive/warning/danger/neutral.",
                "Disabled safety CTA primitive exists and is reusable for proof panel.",
            ],
            test_and_check_instructions=[
                "Create visual/snapshot checks for token usage consistency.",
                "Validate typography scale and spacing/radius/shadow token mapping.",
                "Confirm design layer introduces no backend/API behavior changes.",
            ],
            prompt_text=(
                "Build shared UI component primitives and token infrastructure directly from Frontend Design System v1."
            ),
        ),
        _prompt(
            prompt_key="final_integration_qa_pass",
            title="Prompt 9: Final Integration and QA Pass",
            recommended_model_level="GPT-5.3-Codex reasoning/high",
            scope_summary="Perform end-to-end integration polish, QA checks, and contract conformance review across all frontend pages.",
            target_routes_or_surfaces=[
                "all planned frontend routes",
                "integration-level API usage",
                "design consistency pass",
            ],
            dependencies=[
                "Prompts 1-8 completed",
                "Krok 45 API contract",
                "Krok 46 blueprint",
                "Krok 47 design system",
            ],
            create_or_edit_areas=[
                "cross-page navigation/state handling",
                "shared error/loading patterns",
                "accessibility and responsiveness checks",
                "final safety copy audit",
            ],
            execution_order=9,
            api_endpoints_to_consume=[
                "/dashboard/public-bundle",
                "/dashboard/public-leaderboard",
                "/dashboard/public-agent-profiles/{agent_id}",
                "/dashboard/proof-anchor-panel",
            ],
            design_system_rules=[
                "Run strict consistency audit against Design System v1 tokens and components.",
                "Preserve hierarchy and safety banners defined in blueprint/design-system docs.",
            ],
            criteria=[
                "All pages meet blueprint acceptance states (loading/empty/error/ready).",
                "No prompt introduces forbidden mutation flows or backend contract changes.",
                "Proof submit CTA remains disabled/read-only everywhere it appears.",
            ],
            test_and_check_instructions=[
                "Run route-by-route QA checklist and capture pass/fail notes.",
                "Verify endpoint mapping aligns with Krok 45 snapshot.",
                "Reconfirm no auth/payment/wallet/trading/submit logic was introduced.",
            ],
            prompt_text=(
                "Execute final integration and QA pass for the ANVIANTA frontend build, enforcing strict contract fidelity and safety constraints."
            ),
        ),
    ]


def build_frontend_build_prompt_pack(
    *,
    generated_at: datetime | None = None,
) -> FrontendBuildPromptPackV1:
    ts = (generated_at or DEFAULT_FRONTEND_BUILD_PROMPT_PACK_GENERATED_AT).astimezone(UTC).replace(microsecond=0)
    prompts = _build_prompts()
    prompt_pack = FrontendBuildPromptPackV1(
        generated_at=ts,
        prompt_pack_hash="sha256:pending",
        project="ANVIANTA",
        scope_notes=[
            "Prompt pack is planning/export metadata only.",
            "No UI code is generated by this artifact itself.",
            "Use prompts sequentially from 1 through 9 for first frontend build pass.",
        ],
        prompt_count=len(prompts),
        prompts=prompts,
        artifact_paths={
            "prompt_pack_path": str(DEFAULT_FRONTEND_BUILD_PROMPT_PACK_PATH),
            "manifest_path": str(DEFAULT_FRONTEND_BUILD_PROMPT_PACK_MANIFEST_PATH),
            "markdown_path": str(DEFAULT_FRONTEND_BUILD_PROMPT_PACK_MARKDOWN_PATH),
            "source_frontend_api_contract_snapshot_path": str(DEFAULT_FRONTEND_API_CONTRACT_SNAPSHOT_PATH),
            "source_frontend_page_blueprint_path": str(DEFAULT_FRONTEND_PAGE_BLUEPRINT_PATH),
            "source_frontend_design_system_path": str(DEFAULT_FRONTEND_DESIGN_SYSTEM_PATH),
        },
        metadata={
            "project": "ANVIANTA",
            "prompt_pack_version": "v1",
            "first_frontend_build_gate": "enabled_after_krok_48",
            "ui_implementation_included": False,
            "read_only_planning_scope": True,
        },
    )
    hash_payload = prompt_pack.model_dump(mode="json")
    hash_payload["prompt_pack_hash"] = None
    prompt_pack.prompt_pack_hash = canonical_json_hash(hash_payload)
    return prompt_pack


def validate_frontend_build_prompt_pack(
    *,
    prompt_pack: FrontendBuildPromptPackV1,
) -> FrontendBuildPromptPackV1:
    errors: list[str] = []

    required_prompt_keys = {
        "frontend_project_scaffold",
        "landing_dashboard_overview",
        "arena_lobby_page",
        "public_leaderboard_page",
        "public_agent_profile_page",
        "proof_anchor_governance_page",
        "api_client_data_fetching_layer",
        "ui_component_library_design_tokens",
        "final_integration_qa_pass",
    }
    prompts_by_key = {row.prompt_key: row for row in prompt_pack.prompts}
    missing_prompt_keys = sorted(required_prompt_keys - set(prompts_by_key.keys()))
    if missing_prompt_keys:
        errors.append(f"missing required prompts: {','.join(missing_prompt_keys)}")

    if prompt_pack.prompt_count != len(prompt_pack.prompts):
        errors.append("prompt_count does not match prompts length")

    required_forbidden_actions = set(_common_forbidden_actions())
    for row in prompt_pack.prompts:
        row_actions = set(row.forbidden_actions)
        missing_actions = sorted(required_forbidden_actions - row_actions)
        if missing_actions:
            errors.append(f"prompt {row.prompt_key} missing forbidden actions: {','.join(missing_actions)}")

    proof_prompt = prompts_by_key.get("proof_anchor_governance_page")
    if proof_prompt is None:
        errors.append("proof_anchor_governance_page prompt missing")
    else:
        material = " ".join(
            [
                proof_prompt.prompt_text,
                *proof_prompt.design_system_rules,
                *proof_prompt.acceptance_criteria.criteria,
            ]
        ).lower()
        if "disabled" not in material or "submit" not in material:
            errors.append("proof prompt must explicitly require disabled submit CTA behavior")

    api_client_prompt = prompts_by_key.get("api_client_data_fetching_layer")
    if api_client_prompt is None:
        errors.append("api_client_data_fetching_layer prompt missing")
    else:
        if "/dashboard/public-bundle" not in api_client_prompt.api_endpoints_to_consume:
            errors.append("api client prompt must include /dashboard/public-bundle")

    design_token_prompt = prompts_by_key.get("ui_component_library_design_tokens")
    if design_token_prompt is None:
        errors.append("ui_component_library_design_tokens prompt missing")
    else:
        reference_text = " ".join([*design_token_prompt.scope.dependencies, *design_token_prompt.design_system_rules])
        if "Frontend Design System v1" not in reference_text:
            errors.append("design token prompt must reference Frontend Design System v1")

    expected_hash_payload = prompt_pack.model_dump(mode="json")
    expected_hash_payload["prompt_pack_hash"] = None
    expected_hash = canonical_json_hash(expected_hash_payload)
    if prompt_pack.prompt_pack_hash != expected_hash:
        errors.append("prompt_pack_hash mismatch")

    if errors:
        raise ValueError("; ".join(errors))
    return prompt_pack


def build_frontend_build_prompt_manifest(
    *,
    prompt_pack: FrontendBuildPromptPackV1,
    prompt_pack_path: Path = DEFAULT_FRONTEND_BUILD_PROMPT_PACK_PATH,
    generated_at: datetime | None = None,
) -> FrontendBuildPromptManifestV1:
    ts = (generated_at or prompt_pack.generated_at).astimezone(UTC).replace(microsecond=0)
    payload = {
        "schema_version": "agent_arena.frontend_build_prompt_pack_manifest.v1",
        "prompt_pack_path": str(prompt_pack_path),
        "prompt_count": len(prompt_pack.prompts),
        "prompt_pack_hash": prompt_pack.prompt_pack_hash,
    }
    return FrontendBuildPromptManifestV1(
        generated_at=ts,
        prompt_pack_path=str(prompt_pack_path),
        prompt_count=len(prompt_pack.prompts),
        prompt_pack_hash=prompt_pack.prompt_pack_hash,
        manifest_hash=canonical_json_hash(payload),
    )


def _render_prompt_pack_markdown(prompt_pack: FrontendBuildPromptPackV1) -> str:
    lines: list[str] = []
    lines.append("# Frontend Build Prompt Pack v1")
    lines.append("")
    lines.append(f"- Project: `{prompt_pack.project}`")
    lines.append(f"- Prompt Count: `{prompt_pack.prompt_count}`")
    lines.append(f"- Prompt Pack Hash: `{prompt_pack.prompt_pack_hash}`")
    lines.append("")
    for row in prompt_pack.prompts:
        lines.append(f"## {row.title}")
        lines.append("")
        lines.append(f"- Prompt Key: `{row.prompt_key}`")
        lines.append(f"- Recommended Model: `{row.recommended_model_level}`")
        lines.append(f"- Execution Order: `{row.scope.execution_order}`")
        if row.api_endpoints_to_consume:
            lines.append("- API Endpoints:")
            for endpoint in row.api_endpoints_to_consume:
                lines.append(f"  - `{endpoint}`")
        lines.append("- Prompt Text:")
        lines.append("")
        lines.append(row.prompt_text)
        lines.append("")
    return "\n".join(lines) + "\n"


def export_frontend_build_prompt_pack(
    *,
    prompt_pack_path: Path = DEFAULT_FRONTEND_BUILD_PROMPT_PACK_PATH,
    manifest_path: Path = DEFAULT_FRONTEND_BUILD_PROMPT_PACK_MANIFEST_PATH,
    markdown_path: Path | None = DEFAULT_FRONTEND_BUILD_PROMPT_PACK_MARKDOWN_PATH,
    generated_at: datetime | None = None,
) -> FrontendBuildPromptBuildResultV1:
    prompt_pack = build_frontend_build_prompt_pack(generated_at=generated_at)
    validate_frontend_build_prompt_pack(prompt_pack=prompt_pack)
    manifest = build_frontend_build_prompt_manifest(
        prompt_pack=prompt_pack,
        prompt_pack_path=prompt_pack_path,
        generated_at=generated_at,
    )

    prompt_pack_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    prompt_pack_path.write_text(
        json.dumps(prompt_pack.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    if markdown_path is not None:
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.write_text(_render_prompt_pack_markdown(prompt_pack), encoding="utf-8")
    return FrontendBuildPromptBuildResultV1(prompt_pack=prompt_pack, manifest=manifest)
