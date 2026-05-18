from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.frontend_api_contract_snapshot_v1 import (
    FrontendApiContractBuildResultV1,
    FrontendApiContractManifestV1,
    FrontendApiContractSnapshotV1,
    FrontendApiEndpointContractV1,
    FrontendApiPayloadSectionV1,
    FrontendApiSafetySummaryV1,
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
DEFAULT_ARENA_LOBBY_STATE_PATH = ROOT / "artifacts" / "arena_lobby" / "arena_lobby_state.json"
DEFAULT_FRONTEND_API_CONTRACT_SNAPSHOT_PATH = (
    ROOT / "artifacts" / "frontend_api_contract_snapshot" / "frontend_api_contract_snapshot.json"
)
DEFAULT_FRONTEND_API_CONTRACT_MANIFEST_PATH = (
    ROOT / "artifacts" / "frontend_api_contract_snapshot" / "frontend_api_contract_snapshot_manifest.json"
)
DEFAULT_FRONTEND_API_CONTRACT_GENERATED_AT = datetime(2026, 5, 8, 23, 59, 0, tzinfo=UTC)


def _default_local_only_limitations() -> list[str]:
    return [
        "Local-only deterministic environment. No production auth/session boundary is present.",
        "No live trading, broker integration, payment flow, wallet flow, or blockchain write path is exposed.",
        "Proof anchor panel is a governance/readiness preview and does not perform submit operations.",
        "Payloads can reflect local demo artifacts and fixtures instead of production-scale traffic.",
    ]


def _endpoint(
    *,
    endpoint_id: str,
    path: str,
    purpose: str,
    expected_top_level_fields: list[str],
    response_shape_summary: list[str],
    payload_sections: list[FrontendApiPayloadSectionV1],
    frontend_rendering_notes: list[str],
    artifact_paths: list[str],
) -> FrontendApiEndpointContractV1:
    return FrontendApiEndpointContractV1(
        endpoint_id=endpoint_id,
        method="GET",
        path=path,
        purpose=purpose,
        expected_top_level_fields=expected_top_level_fields,
        response_shape_summary=response_shape_summary,
        payload_sections=payload_sections,
        frontend_rendering_notes=frontend_rendering_notes,
        local_only_limitations=_default_local_only_limitations(),
        safety_flags={
            "read_only": True,
            "no_submit": True,
            "no_network_calls": True,
            "no_blockchain_writes": True,
            "no_private_key_handling": True,
        },
        artifact_paths=artifact_paths,
    )


def _build_endpoint_contracts() -> list[FrontendApiEndpointContractV1]:
    return [
        _endpoint(
            endpoint_id="public_bundle",
            path="/dashboard/public-bundle",
            purpose="Primary web payload for landing/dashboard overview with lobby, leaderboard, profiles, and proof panel context.",
            expected_top_level_fields=[
                "schema_version",
                "generated_at",
                "bundle_hash",
                "summary",
                "arena_lobby_state",
                "public_leaderboard",
                "public_agent_profiles",
                "proof_anchor_panel",
                "safety_flags",
            ],
            response_shape_summary=[
                "Single bundle payload for multi-panel rendering.",
                "Contains nested contracts for lobby, leaderboard, profiles, and proof governance panel.",
            ],
            payload_sections=[
                FrontendApiPayloadSectionV1(
                    section_key="summary",
                    title="Dashboard Summary",
                    purpose="Quick counters and readiness ratios for header KPIs.",
                    expected_top_level_fields=["summary", "safety_flags"],
                    frontend_rendering_notes=[
                        "Render summary counters first for fast dashboard paint.",
                        "Treat all values as read-only display metrics.",
                    ],
                ),
                FrontendApiPayloadSectionV1(
                    section_key="bundle_components",
                    title="Bundle Components",
                    purpose="Nested payloads used by leaderboard, lobby, profile cards, and proof panel widgets.",
                    expected_top_level_fields=[
                        "arena_lobby_state",
                        "public_leaderboard",
                        "public_agent_profiles",
                        "proof_anchor_panel",
                    ],
                    frontend_rendering_notes=[
                        "Prefer component-specific slices for each page section.",
                        "Do not infer mutating actions from any nested field.",
                    ],
                ),
            ],
            frontend_rendering_notes=[
                "Recommended as primary endpoint for landing/dashboard overview.",
                "Use `bundle_hash` as client cache key for deterministic snapshot display.",
            ],
            artifact_paths=[str(DEFAULT_PUBLIC_DASHBOARD_BUNDLE_PATH)],
        ),
        _endpoint(
            endpoint_id="public_bundle_manifest",
            path="/dashboard/public-bundle/manifest",
            purpose="Manifest metadata for deterministic versioning/caching of public dashboard bundle.",
            expected_top_level_fields=[
                "schema_version",
                "generated_at",
                "bundle_path",
                "profile_count",
                "leaderboard_entry_count",
                "bundle_hash",
                "manifest_hash",
            ],
            response_shape_summary=[
                "Manifest-only payload with hash and counts.",
                "Useful for cheap freshness checks before pulling the full bundle.",
            ],
            payload_sections=[
                FrontendApiPayloadSectionV1(
                    section_key="bundle_manifest",
                    title="Bundle Manifest",
                    purpose="Provides deterministic hash and count summary for polling or cache validation.",
                    expected_top_level_fields=["bundle_hash", "manifest_hash", "profile_count", "leaderboard_entry_count"],
                    frontend_rendering_notes=[
                        "No page rendering by itself; use for cache guard or diagnostics.",
                    ],
                )
            ],
            frontend_rendering_notes=[
                "Use with `/dashboard/public-bundle` to avoid unnecessary full payload re-fetches.",
            ],
            artifact_paths=[str(DEFAULT_PUBLIC_DASHBOARD_BUNDLE_MANIFEST_PATH)],
        ),
        _endpoint(
            endpoint_id="public_agent_profiles",
            path="/dashboard/public-agent-profiles",
            purpose="Public profile collection for agent cards, discovery, and profile index pages.",
            expected_top_level_fields=[
                "schema_version",
                "generated_at",
                "profiles_hash",
                "profiles",
                "manifest",
            ],
            response_shape_summary=[
                "Build-result wrapper containing sorted profile list plus manifest.",
                "Profile rows include status, badges, scorecard metrics, and recent timeline entries.",
            ],
            payload_sections=[
                FrontendApiPayloadSectionV1(
                    section_key="profiles_collection",
                    title="Profiles Collection",
                    purpose="Collection payload for list/grid profile rendering and filtering.",
                    expected_top_level_fields=["profiles", "profiles_hash"],
                    frontend_rendering_notes=[
                        "Use `profiles` for cards and list views.",
                        "Use `profiles_hash` as deterministic cache/version marker.",
                    ],
                )
            ],
            frontend_rendering_notes=[
                "Suitable for arena lobby cards and dedicated agent directory page.",
            ],
            artifact_paths=[str(DEFAULT_PUBLIC_AGENT_PROFILES_PATH), str(DEFAULT_PUBLIC_AGENT_PROFILE_MANIFEST_PATH)],
        ),
        _endpoint(
            endpoint_id="public_agent_profile_single",
            path="/dashboard/public-agent-profiles/{agent_id}",
            purpose="Single-agent public profile payload for dedicated agent profile pages.",
            expected_top_level_fields=[
                "schema_version",
                "profile_id",
                "generated_at",
                "profile_hash",
                "agent_id",
                "display_name",
                "summary",
                "scorecard_metrics",
                "recent_timeline_entries",
                "public_profile_status",
            ],
            response_shape_summary=[
                "Single profile contract resolved by `agent_id`.",
                "Returns 404 for unknown agent IDs.",
            ],
            payload_sections=[
                FrontendApiPayloadSectionV1(
                    section_key="agent_identity",
                    title="Agent Identity",
                    purpose="Identity and runtime metadata for page header and badges.",
                    expected_top_level_fields=["agent_id", "display_name", "runtime_type", "badges", "current_leaderboard_rank"],
                    frontend_rendering_notes=[
                        "Render stable identity fields first, then performance sections.",
                    ],
                ),
                FrontendApiPayloadSectionV1(
                    section_key="agent_activity_context",
                    title="Agent Activity Context",
                    purpose="Timeline + metrics context for recent behavior and reliability view.",
                    expected_top_level_fields=["scorecard_metrics", "recent_timeline_entries", "proof_readiness_flag"],
                    frontend_rendering_notes=[
                        "Display timeline as capped recent history.",
                        "Treat flags as informational only.",
                    ],
                ),
            ],
            frontend_rendering_notes=[
                "Use for canonical agent profile routes/pages.",
            ],
            artifact_paths=[str(DEFAULT_PUBLIC_AGENT_PROFILES_PATH)],
        ),
        _endpoint(
            endpoint_id="public_leaderboard",
            path="/dashboard/public-leaderboard",
            purpose="Public ranking table payload for leaderboard page and summary widgets.",
            expected_top_level_fields=[
                "schema_version",
                "generated_at",
                "leaderboard_hash",
                "source_scorecards_hash",
                "entries",
                "metadata",
            ],
            response_shape_summary=[
                "Sorted leaderboard entries with rank, badge, and score slices.",
                "Deterministic ordering supports stable UI pagination and caching.",
            ],
            payload_sections=[
                FrontendApiPayloadSectionV1(
                    section_key="leaderboard_entries",
                    title="Leaderboard Entries",
                    purpose="Ranked rows for table/card leaderboard views.",
                    expected_top_level_fields=["entries", "leaderboard_hash"],
                    frontend_rendering_notes=[
                        "Render rank, display_name, and badge as primary row anchors.",
                        "Use metric columns as secondary detail fields.",
                    ],
                )
            ],
            frontend_rendering_notes=[
                "Recommended for dedicated leaderboard page and compact top-N widgets.",
            ],
            artifact_paths=[str(DEFAULT_PUBLIC_LEADERBOARD_PATH)],
        ),
        _endpoint(
            endpoint_id="public_leaderboard_manifest",
            path="/dashboard/public-leaderboard/manifest",
            purpose="Leaderboard manifest metadata for deterministic hash checks.",
            expected_top_level_fields=[
                "schema_version",
                "generated_at",
                "leaderboard_path",
                "entry_count",
                "source_scorecards_hash",
                "leaderboard_hash",
                "manifest_hash",
            ],
            response_shape_summary=[
                "Manifest payload for lightweight freshness and integrity checks.",
            ],
            payload_sections=[
                FrontendApiPayloadSectionV1(
                    section_key="leaderboard_manifest",
                    title="Leaderboard Manifest",
                    purpose="Hash and count summary without full leaderboard rows.",
                    expected_top_level_fields=["leaderboard_hash", "manifest_hash", "entry_count"],
                    frontend_rendering_notes=[
                        "Use in polling/debug tools, not primary content rendering.",
                    ],
                )
            ],
            frontend_rendering_notes=[
                "Prefer this endpoint before reloading full leaderboard in polling workflows.",
            ],
            artifact_paths=[str(DEFAULT_PUBLIC_LEADERBOARD_MANIFEST_PATH)],
        ),
        _endpoint(
            endpoint_id="proof_anchor_panel",
            path="/dashboard/proof-anchor-panel",
            purpose="Read-only proof anchor governance panel payload for status/checklist/safety display.",
            expected_top_level_fields=[
                "schema_version",
                "project",
                "generated_at",
                "status",
                "governance_bundle_hash",
                "safety_flags_summary",
                "checklist_rows",
                "next_recommended_action",
                "no_submit_confirmation",
                "artifact_paths",
                "panel_hash",
            ],
            response_shape_summary=[
                "Governance/readiness panel contract for proof anchor transparency.",
                "No submit path; status and checklist are display-only.",
            ],
            payload_sections=[
                FrontendApiPayloadSectionV1(
                    section_key="governance_status",
                    title="Governance Status",
                    purpose="Top-level status indicators for proof anchor readiness panel.",
                    expected_top_level_fields=["status", "readiness_status", "dry_run_status", "approval_status"],
                    frontend_rendering_notes=[
                        "Map `status.ui_status` to panel color/state badges.",
                        "Show blocked/warning states without exposing submit actions.",
                    ],
                ),
                FrontendApiPayloadSectionV1(
                    section_key="governance_checklist",
                    title="Checklist And Safety",
                    purpose="Checklist and safety rows for governance traceability.",
                    expected_top_level_fields=["safety_flags_summary", "checklist_rows", "warnings", "artifact_paths"],
                    frontend_rendering_notes=[
                        "Render safety checklist in read-only table format.",
                    ],
                ),
            ],
            frontend_rendering_notes=[
                "Recommended for proof anchor governance panel page/module.",
            ],
            artifact_paths=[str(DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_PATH)],
        ),
        _endpoint(
            endpoint_id="proof_anchor_panel_manifest",
            path="/dashboard/proof-anchor-panel/manifest",
            purpose="Manifest for proof anchor panel hash/size/status checks.",
            expected_top_level_fields=[
                "schema_version",
                "generated_at",
                "panel_path",
                "panel_hash",
                "panel_size_bytes",
                "ui_status",
                "governance_status",
                "governance_bundle_hash",
                "manifest_hash",
            ],
            response_shape_summary=[
                "Manifest-only payload for proof anchor panel integrity and status checks.",
            ],
            payload_sections=[
                FrontendApiPayloadSectionV1(
                    section_key="proof_manifest",
                    title="Proof Panel Manifest",
                    purpose="Compact metadata for panel integrity/status tracking.",
                    expected_top_level_fields=["panel_hash", "panel_size_bytes", "ui_status", "manifest_hash"],
                    frontend_rendering_notes=[
                        "Use as support endpoint for diagnostics or cache checks.",
                    ],
                )
            ],
            frontend_rendering_notes=[
                "Not a primary content endpoint; use for metadata checks.",
            ],
            artifact_paths=[str(DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH)],
        ),
        _endpoint(
            endpoint_id="arena_lobby",
            path="/dashboard/arena-lobby",
            purpose="Arena lobby state payload for pre-round cards and high-level readiness placeholders.",
            expected_top_level_fields=[
                "schema_version",
                "generated_at",
                "arena_cards",
                "registered_agents",
                "global_banner",
                "safety",
            ],
            response_shape_summary=[
                "Lobby-oriented payload for card layouts and readiness placeholders.",
            ],
            payload_sections=[
                FrontendApiPayloadSectionV1(
                    section_key="lobby_cards",
                    title="Lobby Cards",
                    purpose="Arena card rows and registration summary for lobby screens.",
                    expected_top_level_fields=["arena_cards", "registered_agents", "global_banner"],
                    frontend_rendering_notes=[
                        "Map each arena card to a distinct lobby tile.",
                    ],
                )
            ],
            frontend_rendering_notes=[
                "Useful for arena lobby card views and lightweight landing sections.",
            ],
            artifact_paths=[str(DEFAULT_ARENA_LOBBY_STATE_PATH)],
        ),
        _endpoint(
            endpoint_id="registration_snapshot",
            path="/registration/snapshot",
            purpose="Registration snapshot endpoint useful for local lobby/profile debug and fallback bootstrap.",
            expected_top_level_fields=[
                "schema_version",
                "generated_at",
                "owners",
                "agents",
                "enrollments",
            ],
            response_shape_summary=[
                "Registration store snapshot; useful support payload for local tooling.",
            ],
            payload_sections=[
                FrontendApiPayloadSectionV1(
                    section_key="registration_snapshot",
                    title="Registration Snapshot",
                    purpose="Owner/agent/enrollment context for bootstrap and diagnostics.",
                    expected_top_level_fields=["owners", "agents", "enrollments"],
                    frontend_rendering_notes=[
                        "Treat as support endpoint, not primary public dashboard source.",
                    ],
                )
            ],
            frontend_rendering_notes=[
                "Optional fallback source when lobby/public profile payloads are unavailable.",
            ],
            artifact_paths=[],
        ),
    ]


def build_frontend_api_contract_snapshot(
    *,
    generated_at: datetime | None = None,
) -> FrontendApiContractSnapshotV1:
    ts = (generated_at or DEFAULT_FRONTEND_API_CONTRACT_GENERATED_AT).astimezone(UTC).replace(microsecond=0)
    endpoints = _build_endpoint_contracts()
    local_only_limitations = _default_local_only_limitations()
    snapshot = FrontendApiContractSnapshotV1(
        generated_at=ts,
        snapshot_hash="sha256:pending",
        recommended_primary_endpoint="/dashboard/public-bundle",
        endpoint_count=len(endpoints),
        endpoints=endpoints,
        response_shape_summaries=[
            "Public bundle is the recommended primary contract for most frontend pages.",
            "Manifests provide deterministic lightweight hash checks.",
            "Profile and leaderboard endpoints can be consumed as page-specific slices.",
            "Proof anchor panel is governance/readiness display only with no submit path.",
        ],
        recommended_page_mapping={
            "landing_dashboard_overview": ["/dashboard/public-bundle"],
            "arena_lobby_cards": ["/dashboard/arena-lobby", "/dashboard/public-bundle"],
            "leaderboard": ["/dashboard/public-leaderboard", "/dashboard/public-bundle"],
            "agent_profile_pages": ["/dashboard/public-agent-profiles/{agent_id}", "/dashboard/public-agent-profiles"],
            "proof_anchor_governance_panel": ["/dashboard/proof-anchor-panel", "/dashboard/proof-anchor-panel/manifest"],
        },
        safety_summary=FrontendApiSafetySummaryV1(
            local_only=True,
            read_only_contract=True,
            no_submit=True,
            no_network_calls=True,
            no_blockchain_writes=True,
            no_private_key_handling=True,
            no_auth_added=True,
            no_trading_flow_changes=True,
            local_limitations=local_only_limitations,
        ),
        known_local_only_limitations=local_only_limitations,
        artifact_paths={
            "snapshot_path": str(DEFAULT_FRONTEND_API_CONTRACT_SNAPSHOT_PATH),
            "manifest_path": str(DEFAULT_FRONTEND_API_CONTRACT_MANIFEST_PATH),
            "public_bundle_path": str(DEFAULT_PUBLIC_DASHBOARD_BUNDLE_PATH),
            "public_bundle_manifest_path": str(DEFAULT_PUBLIC_DASHBOARD_BUNDLE_MANIFEST_PATH),
            "public_profiles_path": str(DEFAULT_PUBLIC_AGENT_PROFILES_PATH),
            "public_profile_manifest_path": str(DEFAULT_PUBLIC_AGENT_PROFILE_MANIFEST_PATH),
            "public_leaderboard_path": str(DEFAULT_PUBLIC_LEADERBOARD_PATH),
            "public_leaderboard_manifest_path": str(DEFAULT_PUBLIC_LEADERBOARD_MANIFEST_PATH),
            "proof_anchor_panel_path": str(DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_PATH),
            "proof_anchor_panel_manifest_path": str(DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH),
            "arena_lobby_path": str(DEFAULT_ARENA_LOBBY_STATE_PATH),
        },
        metadata={
            "project": "ANVIANTA",
            "contract_kind": "frontend_api_handoff_snapshot",
            "contract_version": "v1",
            "primary_frontend_bundle_endpoint": "/dashboard/public-bundle",
        },
    )

    hash_payload = snapshot.model_dump(mode="json")
    hash_payload["snapshot_hash"] = None
    snapshot.snapshot_hash = canonical_json_hash(hash_payload)
    return snapshot


def validate_frontend_api_contract_snapshot(
    *,
    snapshot: FrontendApiContractSnapshotV1,
) -> FrontendApiContractSnapshotV1:
    errors: list[str] = []

    if snapshot.recommended_primary_endpoint != "/dashboard/public-bundle":
        errors.append("recommended_primary_endpoint must be /dashboard/public-bundle")

    required_paths = {
        "/dashboard/public-bundle",
        "/dashboard/public-bundle/manifest",
        "/dashboard/public-agent-profiles",
        "/dashboard/public-agent-profiles/{agent_id}",
        "/dashboard/public-leaderboard",
        "/dashboard/proof-anchor-panel",
    }
    endpoint_paths = [row.path for row in snapshot.endpoints]
    missing_paths = sorted(required_paths - set(endpoint_paths))
    if missing_paths:
        errors.append(f"missing required endpoint contracts: {','.join(missing_paths)}")

    if snapshot.endpoint_count != len(snapshot.endpoints):
        errors.append("endpoint_count does not match endpoints length")

    seen_paths: set[str] = set()
    for row in snapshot.endpoints:
        if row.method != "GET":
            errors.append(f"endpoint {row.path} must use GET")
        if row.path in seen_paths:
            errors.append(f"duplicate endpoint path: {row.path}")
        seen_paths.add(row.path)
        for key in ("read_only", "no_submit", "no_network_calls", "no_blockchain_writes", "no_private_key_handling"):
            if row.safety_flags.get(key) is not True:
                errors.append(f"endpoint {row.path} missing safety flag {key}=true")

    expected_hash_payload = snapshot.model_dump(mode="json")
    expected_hash_payload["snapshot_hash"] = None
    expected_hash = canonical_json_hash(expected_hash_payload)
    if snapshot.snapshot_hash != expected_hash:
        errors.append("snapshot_hash mismatch")

    if snapshot.safety_summary.local_only is not True:
        errors.append("safety_summary.local_only must be true")
    if snapshot.safety_summary.no_submit is not True:
        errors.append("safety_summary.no_submit must be true")
    if snapshot.safety_summary.no_network_calls is not True:
        errors.append("safety_summary.no_network_calls must be true")
    if snapshot.safety_summary.no_blockchain_writes is not True:
        errors.append("safety_summary.no_blockchain_writes must be true")
    if snapshot.safety_summary.no_trading_flow_changes is not True:
        errors.append("safety_summary.no_trading_flow_changes must be true")

    if errors:
        raise ValueError("; ".join(errors))
    return snapshot


def build_frontend_api_contract_manifest(
    *,
    snapshot: FrontendApiContractSnapshotV1,
    snapshot_path: Path = DEFAULT_FRONTEND_API_CONTRACT_SNAPSHOT_PATH,
    generated_at: datetime | None = None,
) -> FrontendApiContractManifestV1:
    ts = (generated_at or snapshot.generated_at).astimezone(UTC).replace(microsecond=0)
    payload = {
        "schema_version": "agent_arena.frontend_api_contract_snapshot_manifest.v1",
        "snapshot_path": str(snapshot_path),
        "endpoint_count": len(snapshot.endpoints),
        "snapshot_hash": snapshot.snapshot_hash,
    }
    return FrontendApiContractManifestV1(
        generated_at=ts,
        snapshot_path=str(snapshot_path),
        endpoint_count=len(snapshot.endpoints),
        snapshot_hash=snapshot.snapshot_hash,
        manifest_hash=canonical_json_hash(payload),
    )


def export_frontend_api_contract_snapshot(
    *,
    snapshot_path: Path = DEFAULT_FRONTEND_API_CONTRACT_SNAPSHOT_PATH,
    manifest_path: Path = DEFAULT_FRONTEND_API_CONTRACT_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> FrontendApiContractBuildResultV1:
    snapshot = build_frontend_api_contract_snapshot(generated_at=generated_at)
    validate_frontend_api_contract_snapshot(snapshot=snapshot)
    manifest = build_frontend_api_contract_manifest(
        snapshot=snapshot,
        snapshot_path=snapshot_path,
        generated_at=generated_at,
    )

    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    snapshot_path.write_text(
        json.dumps(snapshot.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return FrontendApiContractBuildResultV1(snapshot=snapshot, manifest=manifest)
