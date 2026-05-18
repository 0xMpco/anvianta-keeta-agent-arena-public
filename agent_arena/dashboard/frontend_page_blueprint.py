from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.frontend_page_blueprint_v1 import (
    FrontendComponentBlueprintV1,
    FrontendCtaBlueprintV1,
    FrontendDataDependencyV1,
    FrontendPageBlueprintBuildResultV1,
    FrontendPageBlueprintManifestV1,
    FrontendPageBlueprintV1,
    FrontendPageSectionV1,
    FrontendStateBlueprintV1,
)
from agent_arena.dashboard.frontend_api_contract_snapshot import (
    DEFAULT_FRONTEND_API_CONTRACT_MANIFEST_PATH,
    DEFAULT_FRONTEND_API_CONTRACT_SNAPSHOT_PATH,
)
from agent_arena.dashboard.proof_anchor_dashboard_panel import (
    DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH,
    DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_PATH,
)
from agent_arena.dashboard.public_agent_profile import (
    DEFAULT_PUBLIC_AGENT_PROFILE_MANIFEST_PATH,
    DEFAULT_PUBLIC_AGENT_PROFILES_PATH,
)
from agent_arena.dashboard.public_dashboard_bundle import (
    DEFAULT_PUBLIC_DASHBOARD_BUNDLE_MANIFEST_PATH,
    DEFAULT_PUBLIC_DASHBOARD_BUNDLE_PATH,
)
from agent_arena.dashboard.public_leaderboard import (
    DEFAULT_PUBLIC_LEADERBOARD_MANIFEST_PATH,
    DEFAULT_PUBLIC_LEADERBOARD_PATH,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FRONTEND_PAGE_BLUEPRINT_PATH = ROOT / "artifacts" / "frontend_page_blueprint" / "frontend_page_blueprint.json"
DEFAULT_FRONTEND_PAGE_BLUEPRINT_MANIFEST_PATH = (
    ROOT / "artifacts" / "frontend_page_blueprint" / "frontend_page_blueprint_manifest.json"
)
DEFAULT_FRONTEND_PAGE_BLUEPRINT_GENERATED_AT = datetime(2026, 5, 9, 0, 15, 0, tzinfo=UTC)


def _state(*, state_key: str, title: str, description: str, user_copy: str) -> FrontendStateBlueprintV1:
    return FrontendStateBlueprintV1(
        state_key=state_key,  # type: ignore[arg-type]
        title=title,
        description=description,
        user_copy=user_copy,
    )


def _dependency(
    *,
    dependency_key: str,
    endpoint_path: str,
    purpose: str,
    required: bool = True,
    expected_top_level_fields: list[str] | None = None,
) -> FrontendDataDependencyV1:
    return FrontendDataDependencyV1(
        dependency_key=dependency_key,
        method="GET",
        endpoint_path=endpoint_path,
        purpose=purpose,
        required=required,
        expected_top_level_fields=expected_top_level_fields or [],
    )


def _cta(
    *,
    cta_key: str,
    label: str,
    enabled: bool,
    enabled_condition: str,
    disabled_reason: str | None = None,
    safety_note: str | None = None,
) -> FrontendCtaBlueprintV1:
    return FrontendCtaBlueprintV1(
        cta_key=cta_key,
        label=label,
        enabled=enabled,
        enabled_condition=enabled_condition,
        disabled_reason=disabled_reason,
        safety_note=safety_note,
    )


def _component(
    *,
    component_key: str,
    title: str,
    purpose: str,
    visual_priority: str,
    data_dependencies: list[FrontendDataDependencyV1],
    state_blueprints: list[FrontendStateBlueprintV1],
    ctas: list[FrontendCtaBlueprintV1],
    rendering_notes: list[str],
    safety_copy: list[str],
) -> FrontendComponentBlueprintV1:
    return FrontendComponentBlueprintV1(
        component_key=component_key,
        title=title,
        purpose=purpose,
        visual_priority=visual_priority,  # type: ignore[arg-type]
        data_dependencies=data_dependencies,
        state_blueprints=state_blueprints,
        ctas=ctas,
        rendering_notes=rendering_notes,
        safety_copy=safety_copy,
    )


def _common_page_states() -> tuple[FrontendStateBlueprintV1, FrontendStateBlueprintV1, FrontendStateBlueprintV1]:
    return (
        _state(
            state_key="loading",
            title="Loading",
            description="Show skeletons/placeholders while read-only dashboard artifacts are loading.",
            user_copy="Loading local dashboard data...",
        ),
        _state(
            state_key="empty",
            title="No data available",
            description="Show clear empty-state copy when required local artifacts are not populated yet.",
            user_copy="No records are available yet. Run local demos/artifact builders and refresh.",
        ),
        _state(
            state_key="error",
            title="Data unavailable",
            description="Show non-destructive error copy with retry action for read-only fetch failures.",
            user_copy="Could not load this page from local API artifacts. Please retry.",
        ),
    )


def _local_limitations() -> list[str]:
    return [
        "Local-only artifact-backed planning blueprint.",
        "No auth/session/identity permissions boundary is represented in this v1 blueprint.",
        "No trading execution, broker flow, payment flow, wallet flow, or blockchain submit action is exposed.",
        "Proof-anchor panel remains governance/readiness visualization only; submit actions remain disabled.",
    ]


def _build_pages() -> list[FrontendPageSectionV1]:
    loading_state, empty_state, error_state = _common_page_states()
    page_safety = [
        "Read-only UI planning only. No action in this blueprint should imply mutation.",
        "Do not expose submit, private-key, or wallet actions on any page in v1.",
    ]

    dashboard_page = FrontendPageSectionV1(
        page_key="dashboard_overview",
        page_title="Landing / Dashboard Overview",
        route_suggestion="/",
        purpose="Single high-level overview that composes lobby, leaderboard, profile, and proof readiness context.",
        visual_priority="high",
        primary_endpoints=[
            _dependency(
                dependency_key="public_bundle",
                endpoint_path="/dashboard/public-bundle",
                purpose="Primary aggregated dashboard payload.",
                expected_top_level_fields=["summary", "arena_lobby_state", "public_leaderboard", "public_agent_profiles", "proof_anchor_panel"],
            ),
            _dependency(
                dependency_key="public_bundle_manifest",
                endpoint_path="/dashboard/public-bundle/manifest",
                purpose="Deterministic hash metadata for cache checks.",
                required=False,
                expected_top_level_fields=["bundle_hash", "manifest_hash"],
            ),
        ],
        required_sections=["summary_kpi_strip", "leaderboard_preview", "agent_highlights", "proof_status_preview", "safety_banner"],
        components=[
            _component(
                component_key="dashboard_kpi_cards",
                title="Overview KPI Cards",
                purpose="Render top-level counts and readiness ratio from bundle summary.",
                visual_priority="high",
                data_dependencies=[_dependency(dependency_key="bundle_summary", endpoint_path="/dashboard/public-bundle", purpose="summary counters", expected_top_level_fields=["summary"])],
                state_blueprints=[loading_state, empty_state, error_state],
                ctas=[_cta(cta_key="open_lobby_page", label="Open Arena Lobby", enabled=True, enabled_condition="Always enabled for navigation-only flow.")],
                rendering_notes=["Render KPI strip above fold.", "Prefer deterministic numbers without client-side recomputation."],
                safety_copy=["Read-only metrics. No execution or submit operation."],
            ),
            _component(
                component_key="dashboard_safety_banner",
                title="Safety Banner",
                purpose="Persistent copy clarifying local-only mode and no-submit guarantees.",
                visual_priority="high",
                data_dependencies=[_dependency(dependency_key="bundle_safety_flags", endpoint_path="/dashboard/public-bundle", purpose="display safety flags", expected_top_level_fields=["safety_flags"])],
                state_blueprints=[loading_state, empty_state, error_state],
                ctas=[],
                rendering_notes=["Pin near top of page as contextual disclaimer."],
                safety_copy=["No live trading. No blockchain writes. No private key operations."],
            ),
        ],
        loading_state=loading_state,
        empty_state=empty_state,
        error_state=error_state,
        page_safety_copy=page_safety,
        page_ctas=[_cta(cta_key="dashboard_refresh", label="Refresh Data", enabled=True, enabled_condition="Read-only refetch only.")],
    )

    lobby_page = FrontendPageSectionV1(
        page_key="arena_lobby",
        page_title="Arena Lobby",
        route_suggestion="/arena-lobby",
        purpose="Card-oriented arena readiness page with eligibility/enrollment context and disclaimers.",
        visual_priority="high",
        primary_endpoints=[
            _dependency(
                dependency_key="arena_lobby",
                endpoint_path="/dashboard/arena-lobby",
                purpose="Arena card and enrollment-oriented lobby payload.",
                expected_top_level_fields=["arena_cards", "registered_agents", "current_enrollments", "disclaimers"],
            ),
            _dependency(
                dependency_key="public_bundle_context",
                endpoint_path="/dashboard/public-bundle",
                purpose="Optional context bridge to shared summary and leaderboard snippets.",
                required=False,
                expected_top_level_fields=["summary", "public_leaderboard"],
            ),
        ],
        required_sections=["arena_cards", "agent_roster", "enrollment_snapshot", "lobby_disclaimers"],
        components=[
            _component(
                component_key="lobby_arena_cards",
                title="Arena Cards Grid",
                purpose="Render one card per arena with readiness placeholders and supported actions/risk controls.",
                visual_priority="high",
                data_dependencies=[_dependency(dependency_key="lobby_cards", endpoint_path="/dashboard/arena-lobby", purpose="arena cards", expected_top_level_fields=["arena_cards"])],
                state_blueprints=[loading_state, empty_state, error_state],
                ctas=[
                    _cta(cta_key="view_leaderboard", label="View Leaderboard", enabled=True, enabled_condition="Navigation-only CTA."),
                    _cta(
                        cta_key="join_arena_submit",
                        label="Join Arena (Disabled)",
                        enabled=False,
                        enabled_condition="Never enabled in v1 blueprint.",
                        disabled_reason="Enrollment mutation is out of scope for read-only frontend blueprint v1.",
                        safety_note="Keep disabled until separate authenticated mutation workflow is explicitly designed.",
                    ),
                ],
                rendering_notes=["Sort cards by canonical arena order from payload.", "Show placeholder status as informational badge only."],
                safety_copy=["No enrollment mutation or account-changing actions in this page plan."],
            )
        ],
        loading_state=loading_state,
        empty_state=empty_state,
        error_state=error_state,
        page_safety_copy=page_safety,
        page_ctas=[],
    )

    leaderboard_page = FrontendPageSectionV1(
        page_key="public_leaderboard",
        page_title="Public Leaderboard",
        route_suggestion="/leaderboard",
        purpose="Read-only ranking page focused on deterministic agent score ordering and badges.",
        visual_priority="high",
        primary_endpoints=[
            _dependency(
                dependency_key="public_leaderboard",
                endpoint_path="/dashboard/public-leaderboard",
                purpose="Ranked leaderboard entries.",
                expected_top_level_fields=["leaderboard_hash", "entries", "metadata"],
            ),
            _dependency(
                dependency_key="public_leaderboard_manifest",
                endpoint_path="/dashboard/public-leaderboard/manifest",
                purpose="Hash/count metadata for lightweight freshness checks.",
                required=False,
                expected_top_level_fields=["leaderboard_hash", "manifest_hash", "entry_count"],
            ),
        ],
        required_sections=["leaderboard_table", "badge_legend", "safety_disclaimer"],
        components=[
            _component(
                component_key="leaderboard_table",
                title="Leaderboard Table",
                purpose="Render rank, badge, score, reliability, activity, and execution success metrics.",
                visual_priority="high",
                data_dependencies=[_dependency(dependency_key="leaderboard_rows", endpoint_path="/dashboard/public-leaderboard", purpose="entry rows", expected_top_level_fields=["entries"])],
                state_blueprints=[loading_state, empty_state, error_state],
                ctas=[_cta(cta_key="open_agent_profile", label="View Agent Profile", enabled=True, enabled_condition="Enabled when row has valid `agent_id`.")],
                rendering_notes=["Keep rank and display name pinned in first columns.", "Avoid implying financial-return guarantees from score display."],
                safety_copy=["Scores are local placeholder performance metrics, not investment advice."],
            )
        ],
        loading_state=loading_state,
        empty_state=empty_state,
        error_state=error_state,
        page_safety_copy=page_safety,
        page_ctas=[_cta(cta_key="refresh_leaderboard", label="Refresh Leaderboard", enabled=True, enabled_condition="Read-only refetch.")],
    )

    profile_page = FrontendPageSectionV1(
        page_key="agent_profile",
        page_title="Agent Profile",
        route_suggestion="/agents/{agent_id}",
        purpose="Dedicated public profile page for one agent identity, metrics, timeline, and readiness context.",
        visual_priority="high",
        primary_endpoints=[
            _dependency(
                dependency_key="single_profile",
                endpoint_path="/dashboard/public-agent-profiles/{agent_id}",
                purpose="Primary profile payload resolved by `agent_id`.",
                expected_top_level_fields=["agent_id", "display_name", "summary", "scorecard_metrics", "recent_timeline_entries", "public_profile_status"],
            ),
            _dependency(
                dependency_key="profiles_index",
                endpoint_path="/dashboard/public-agent-profiles",
                purpose="Fallback/list context for profile routing and navigation.",
                required=False,
                expected_top_level_fields=["profiles", "profiles_hash"],
            ),
        ],
        required_sections=["profile_header", "performance_metrics", "timeline_activity", "proof_readiness", "safety_disclaimer"],
        components=[
            _component(
                component_key="agent_profile_header",
                title="Agent Header",
                purpose="Identity header with badge and rank context.",
                visual_priority="high",
                data_dependencies=[_dependency(dependency_key="profile_identity", endpoint_path="/dashboard/public-agent-profiles/{agent_id}", purpose="identity fields", expected_top_level_fields=["display_name", "badges", "current_leaderboard_rank"])],
                state_blueprints=[loading_state, empty_state, error_state],
                ctas=[_cta(cta_key="back_to_leaderboard", label="Back to Leaderboard", enabled=True, enabled_condition="Navigation-only.")],
                rendering_notes=["Display profile status chip near title.", "Keep profile hash in dev/debug tooltip only."],
                safety_copy=["Profile data is read-only and artifact-backed in local mode."],
            ),
            _component(
                component_key="agent_timeline_panel",
                title="Recent Timeline Panel",
                purpose="Recent events section showing capped activity context.",
                visual_priority="medium",
                data_dependencies=[_dependency(dependency_key="profile_timeline", endpoint_path="/dashboard/public-agent-profiles/{agent_id}", purpose="timeline rows", expected_top_level_fields=["recent_timeline_entries"])],
                state_blueprints=[loading_state, empty_state, error_state],
                ctas=[],
                rendering_notes=["Keep timeline list compact; payload is intentionally capped for lightweight rendering."],
                safety_copy=[],
            ),
        ],
        loading_state=loading_state,
        empty_state=empty_state,
        error_state=error_state,
        page_safety_copy=page_safety,
        page_ctas=[],
    )

    proof_page = FrontendPageSectionV1(
        page_key="proof_anchor_governance",
        page_title="Proof Anchor Governance",
        route_suggestion="/proof-anchor-governance",
        purpose="Read-only governance/readiness page for proof-anchor status, checklist, and local safety flags.",
        visual_priority="high",
        primary_endpoints=[
            _dependency(
                dependency_key="proof_anchor_panel",
                endpoint_path="/dashboard/proof-anchor-panel",
                purpose="Primary governance panel payload for status, checklist, and safety rows.",
                expected_top_level_fields=["status", "safety_flags_summary", "checklist_rows", "next_recommended_action", "no_submit_confirmation"],
            ),
            _dependency(
                dependency_key="proof_anchor_panel_manifest",
                endpoint_path="/dashboard/proof-anchor-panel/manifest",
                purpose="Integrity/status metadata for governance panel.",
                required=False,
                expected_top_level_fields=["panel_hash", "ui_status", "manifest_hash"],
            ),
        ],
        required_sections=["governance_status", "safety_rows", "checklist", "next_action", "no_submit_banner"],
        components=[
            _component(
                component_key="proof_status_header",
                title="Proof Governance Status Header",
                purpose="Top-level status panel for governance UI state.",
                visual_priority="high",
                data_dependencies=[_dependency(dependency_key="proof_status", endpoint_path="/dashboard/proof-anchor-panel", purpose="status object", expected_top_level_fields=["status"])],
                state_blueprints=[loading_state, empty_state, error_state],
                ctas=[],
                rendering_notes=["Map ui_status to deterministic status badge.", "Never render a submit-capable button from this status block."],
                safety_copy=["Status is informational only. No submit operation is available in this page blueprint."],
            ),
            _component(
                component_key="proof_safety_checklist",
                title="Safety and Checklist Table",
                purpose="Display governance checklist rows and explicit safety flags.",
                visual_priority="high",
                data_dependencies=[_dependency(dependency_key="proof_rows", endpoint_path="/dashboard/proof-anchor-panel", purpose="safety and checklist rows", expected_top_level_fields=["safety_flags_summary", "checklist_rows"])],
                state_blueprints=[loading_state, empty_state, error_state],
                ctas=[
                    _cta(
                        cta_key="submit_proof_anchor",
                        label="Submit to Network (Disabled)",
                        enabled=False,
                        enabled_condition="Always disabled in v1 read-only blueprint.",
                        disabled_reason="Submit path is intentionally out of scope; this panel is governance/readiness display only.",
                        safety_note="Keep disabled until a separate reviewed submit workflow is approved.",
                    )
                ],
                rendering_notes=["Show disabled CTA with explicit reason text.", "Place no-submit confirmation copy near CTA."],
                safety_copy=["No network calls. No blockchain writes. No private key handling."],
            ),
        ],
        loading_state=loading_state,
        empty_state=empty_state,
        error_state=error_state,
        page_safety_copy=[
            *page_safety,
            "Proof governance page must display disabled submit guidance at all times in v1.",
        ],
        page_ctas=[
            _cta(
                cta_key="submit_proof_anchor_page_level",
                label="Submit to Network (Disabled)",
                enabled=False,
                enabled_condition="Never enabled in v1.",
                disabled_reason="Read-only governance page by design. Submit is not available.",
                safety_note="Do not add submit behavior in this blueprint version.",
            )
        ],
    )

    developer_page = FrontendPageSectionV1(
        page_key="developer_api_contract",
        page_title="Developer / API Contract",
        route_suggestion="/developer/api-contract",
        purpose="Developer-facing page summarizing contract snapshot and blueprint hashes for frontend integration checks.",
        visual_priority="medium",
        primary_endpoints=[
            _dependency(
                dependency_key="frontend_api_contract",
                endpoint_path="/dashboard/frontend-api-contract",
                purpose="Read-only API contract snapshot for frontend integration.",
                expected_top_level_fields=["snapshot_hash", "recommended_primary_endpoint", "endpoints"],
            ),
            _dependency(
                dependency_key="frontend_api_contract_manifest",
                endpoint_path="/dashboard/frontend-api-contract/manifest",
                purpose="Manifest metadata for API contract snapshot.",
                required=False,
                expected_top_level_fields=["snapshot_hash", "manifest_hash"],
            ),
            _dependency(
                dependency_key="frontend_page_blueprint_manifest",
                endpoint_path="/dashboard/frontend-page-blueprint/manifest",
                purpose="Current blueprint hash and page count for developer traceability.",
                required=False,
                expected_top_level_fields=["blueprint_hash", "manifest_hash", "page_count"],
            ),
        ],
        required_sections=["contract_hash_summary", "endpoint_matrix", "local_mode_notice"],
        components=[
            _component(
                component_key="contract_hash_panel",
                title="Contract Hash Panel",
                purpose="Display snapshot/blueprint hashes and schema versions.",
                visual_priority="medium",
                data_dependencies=[
                    _dependency(dependency_key="api_contract_hashes", endpoint_path="/dashboard/frontend-api-contract/manifest", purpose="api contract hash", expected_top_level_fields=["snapshot_hash", "manifest_hash"]),
                    _dependency(dependency_key="blueprint_hashes", endpoint_path="/dashboard/frontend-page-blueprint/manifest", purpose="blueprint hash", expected_top_level_fields=["blueprint_hash", "manifest_hash"], required=False),
                ],
                state_blueprints=[loading_state, empty_state, error_state],
                ctas=[],
                rendering_notes=["Prefer monospaced hash text for easy copy/compare."],
                safety_copy=["Developer diagnostics only. No mutation actions."],
            )
        ],
        loading_state=loading_state,
        empty_state=empty_state,
        error_state=error_state,
        page_safety_copy=page_safety,
        page_ctas=[],
    )

    return [dashboard_page, lobby_page, leaderboard_page, profile_page, proof_page, developer_page]


def build_frontend_page_blueprint(
    *,
    generated_at: datetime | None = None,
) -> FrontendPageBlueprintV1:
    ts = (generated_at or DEFAULT_FRONTEND_PAGE_BLUEPRINT_GENERATED_AT).astimezone(UTC).replace(microsecond=0)
    pages = _build_pages()
    blueprint = FrontendPageBlueprintV1(
        generated_at=ts,
        blueprint_hash="sha256:pending",
        recommended_primary_data_source="/dashboard/public-bundle",
        page_count=len(pages),
        pages=pages,
        global_safety_copy=[
            "This blueprint is planning metadata only, not a UI implementation.",
            "All pages are read-only and must avoid submit/mutation behavior in v1.",
            "No private-key, wallet, broker, payment, or blockchain write actions are included.",
        ],
        known_local_only_limitations=_local_limitations(),
        artifact_paths={
            "blueprint_path": str(DEFAULT_FRONTEND_PAGE_BLUEPRINT_PATH),
            "manifest_path": str(DEFAULT_FRONTEND_PAGE_BLUEPRINT_MANIFEST_PATH),
            "frontend_api_contract_snapshot_path": str(DEFAULT_FRONTEND_API_CONTRACT_SNAPSHOT_PATH),
            "frontend_api_contract_manifest_path": str(DEFAULT_FRONTEND_API_CONTRACT_MANIFEST_PATH),
            "public_bundle_path": str(DEFAULT_PUBLIC_DASHBOARD_BUNDLE_PATH),
            "public_bundle_manifest_path": str(DEFAULT_PUBLIC_DASHBOARD_BUNDLE_MANIFEST_PATH),
            "public_leaderboard_path": str(DEFAULT_PUBLIC_LEADERBOARD_PATH),
            "public_leaderboard_manifest_path": str(DEFAULT_PUBLIC_LEADERBOARD_MANIFEST_PATH),
            "public_agent_profiles_path": str(DEFAULT_PUBLIC_AGENT_PROFILES_PATH),
            "public_agent_profile_manifest_path": str(DEFAULT_PUBLIC_AGENT_PROFILE_MANIFEST_PATH),
            "proof_anchor_panel_path": str(DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_PATH),
            "proof_anchor_panel_manifest_path": str(DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH),
        },
        metadata={
            "project": "ANVIANTA",
            "blueprint_version": "v1",
            "planning_scope": "frontend_page_requirements_only",
            "ui_implementation_included": False,
        },
    )
    hash_payload = blueprint.model_dump(mode="json")
    hash_payload["blueprint_hash"] = None
    blueprint.blueprint_hash = canonical_json_hash(hash_payload)
    return blueprint


def validate_frontend_page_blueprint(
    *,
    blueprint: FrontendPageBlueprintV1,
) -> FrontendPageBlueprintV1:
    errors: list[str] = []
    if blueprint.recommended_primary_data_source != "/dashboard/public-bundle":
        errors.append("recommended_primary_data_source must be /dashboard/public-bundle")
    if blueprint.page_count != len(blueprint.pages):
        errors.append("page_count does not match pages length")

    required_pages = {
        "dashboard_overview",
        "arena_lobby",
        "public_leaderboard",
        "agent_profile",
        "proof_anchor_governance",
        "developer_api_contract",
    }
    pages_by_key = {row.page_key: row for row in blueprint.pages}
    missing = sorted(required_pages - set(pages_by_key.keys()))
    if missing:
        errors.append(f"missing required pages: {','.join(missing)}")

    for page in blueprint.pages:
        if page.loading_state.state_key != "loading":
            errors.append(f"{page.page_key} missing loading state blueprint")
        if page.empty_state.state_key != "empty":
            errors.append(f"{page.page_key} missing empty state blueprint")
        if page.error_state.state_key != "error":
            errors.append(f"{page.page_key} missing error state blueprint")

    proof_page = pages_by_key.get("proof_anchor_governance")
    if proof_page is None:
        errors.append("proof_anchor_governance page missing")
    else:
        all_ctas = [*proof_page.page_ctas]
        for component in proof_page.components:
            all_ctas.extend(component.ctas)
        submit_cta = next((row for row in all_ctas if row.cta_key in {"submit_proof_anchor", "submit_proof_anchor_page_level"}), None)
        if submit_cta is None:
            errors.append("proof page missing disabled submit CTA guidance")
        elif submit_cta.enabled:
            errors.append("proof page submit CTA must be disabled")

    hash_payload = blueprint.model_dump(mode="json")
    hash_payload["blueprint_hash"] = None
    expected_hash = canonical_json_hash(hash_payload)
    if blueprint.blueprint_hash != expected_hash:
        errors.append("blueprint_hash mismatch")

    if errors:
        raise ValueError("; ".join(errors))
    return blueprint


def build_frontend_page_blueprint_manifest(
    *,
    blueprint: FrontendPageBlueprintV1,
    blueprint_path: Path = DEFAULT_FRONTEND_PAGE_BLUEPRINT_PATH,
    generated_at: datetime | None = None,
) -> FrontendPageBlueprintManifestV1:
    ts = (generated_at or blueprint.generated_at).astimezone(UTC).replace(microsecond=0)
    payload = {
        "schema_version": "agent_arena.frontend_page_blueprint_manifest.v1",
        "blueprint_path": str(blueprint_path),
        "page_count": len(blueprint.pages),
        "blueprint_hash": blueprint.blueprint_hash,
    }
    return FrontendPageBlueprintManifestV1(
        generated_at=ts,
        blueprint_path=str(blueprint_path),
        page_count=len(blueprint.pages),
        blueprint_hash=blueprint.blueprint_hash,
        manifest_hash=canonical_json_hash(payload),
    )


def export_frontend_page_blueprint(
    *,
    blueprint_path: Path = DEFAULT_FRONTEND_PAGE_BLUEPRINT_PATH,
    manifest_path: Path = DEFAULT_FRONTEND_PAGE_BLUEPRINT_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> FrontendPageBlueprintBuildResultV1:
    blueprint = build_frontend_page_blueprint(generated_at=generated_at)
    validate_frontend_page_blueprint(blueprint=blueprint)
    manifest = build_frontend_page_blueprint_manifest(
        blueprint=blueprint,
        blueprint_path=blueprint_path,
        generated_at=generated_at,
    )

    blueprint_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    blueprint_path.write_text(json.dumps(blueprint.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return FrontendPageBlueprintBuildResultV1(blueprint=blueprint, manifest=manifest)
