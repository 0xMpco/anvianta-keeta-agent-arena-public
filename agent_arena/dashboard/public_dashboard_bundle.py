from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.agent_performance_scorecard_v1 import AgentPerformanceScorecardV1
from agent_arena.contracts.agent_performance_timeline_v1 import AgentPerformanceTimelineV1
from agent_arena.contracts.agent_runtime_adapter_v1 import AgentRuntimeAdapterCatalogV1
from agent_arena.contracts.arena_lobby_v1 import ArenaLobbyStateV1
from agent_arena.contracts.proof_anchor_dashboard_panel_v1 import ProofAnchorDashboardPanelV1
from agent_arena.contracts.public_agent_profile_v1 import PublicAgentProfileV1
from agent_arena.contracts.public_dashboard_bundle_v1 import (
    PublicDashboardBundleBuildResultV1,
    PublicDashboardBundleManifestV1,
    PublicDashboardBundleSummaryV1,
    PublicDashboardBundleV1,
)
from agent_arena.contracts.public_leaderboard_v1 import PublicLeaderboardV1
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.kernel.reward_policy import get_reward_mode


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PUBLIC_DASHBOARD_BUNDLE_PATH = ROOT / "artifacts" / "public_dashboard_bundle" / "public_dashboard_bundle.json"
DEFAULT_PUBLIC_DASHBOARD_BUNDLE_MANIFEST_PATH = (
    ROOT / "artifacts" / "public_dashboard_bundle" / "public_dashboard_bundle_manifest.json"
)


def _round_metric(value: float) -> float:
    return round(value, 6)


def build_public_dashboard_bundle(
    *,
    arena_lobby_state: ArenaLobbyStateV1,
    public_leaderboard: PublicLeaderboardV1,
    public_agent_profiles: list[PublicAgentProfileV1],
    scorecards: list[AgentPerformanceScorecardV1],
    timeline: AgentPerformanceTimelineV1,
    runtime_adapter_catalog: AgentRuntimeAdapterCatalogV1,
    proof_anchor_panel: ProofAnchorDashboardPanelV1 | None = None,
    generated_at: datetime | None = None,
) -> PublicDashboardBundleV1:
    ts = (generated_at or timeline.generated_at).astimezone(UTC).replace(microsecond=0)

    profiles = sorted(public_agent_profiles, key=lambda row: row.agent_id)
    proof_ready_count = len([row for row in profiles if row.proof_readiness_flag])
    profile_count = len(profiles)

    scorecard_agent_count = len(scorecards)
    avg_placeholder_score = _round_metric(
        sum(row.metrics.placeholder_performance_score for row in scorecards) / max(1, scorecard_agent_count)
    )

    event_type_counts = dict(sorted(Counter([row.event_type for row in timeline.entries]).items()))

    summary = PublicDashboardBundleSummaryV1(
        arena_count=len(arena_lobby_state.arena_cards),
        lobby_registered_agent_count=len(arena_lobby_state.registered_agents),
        leaderboard_entry_count=len(public_leaderboard.entries),
        public_profile_count=profile_count,
        scorecard_agent_count=scorecard_agent_count,
        timeline_entry_count=len(timeline.entries),
        runtime_adapter_count=len(runtime_adapter_catalog.specs),
        proof_ready_agent_count=proof_ready_count,
        proof_ready_ratio=_round_metric(proof_ready_count / max(1, profile_count)),
    )

    bundle = PublicDashboardBundleV1(
        generated_at=ts,
        bundle_hash="sha256:pending",
        summary=summary,
        arena_lobby_state=arena_lobby_state,
        public_leaderboard=public_leaderboard,
        public_agent_profiles=profiles,
        scorecards_summary={
            "scorecard_agent_count": scorecard_agent_count,
            "average_placeholder_performance_score": avg_placeholder_score,
            "proof_ready_agent_count": len([row for row in scorecards if row.metrics.proof_readiness_flag]),
        },
        timeline_summary={
            "timeline_hash": timeline.timeline_hash,
            "entry_count": len(timeline.entries),
            "warning_count": len(timeline.warnings),
            "event_type_counts": json.dumps(event_type_counts, ensure_ascii=True, sort_keys=True),
        },
        runtime_adapter_catalog_summary={
            "schema_version": runtime_adapter_catalog.schema_version,
            "runtime_adapter_count": len(runtime_adapter_catalog.specs),
            "runtime_types": ",".join(sorted([row.runtime_type.value for row in runtime_adapter_catalog.specs])),
        },
        proof_readiness_summary={
            "proof_ready_agent_count": proof_ready_count,
            "proof_ready_ratio": _round_metric(proof_ready_count / max(1, profile_count)),
            "top_rank_proof_ready": bool(
                public_leaderboard.entries
                and next((row for row in profiles if row.agent_id == public_leaderboard.entries[0].agent_id), None)
                and next((row for row in profiles if row.agent_id == public_leaderboard.entries[0].agent_id), None).proof_readiness_flag
            ),
        },
        keeta_anchor_status_placeholder={
            "status": "PLACEHOLDER",
            "mode": "NO_SUBMIT",
            "note": "Public bundle carries read-only placeholder only; no Keeta submit/discovery operations.",
        },
        proof_anchor_panel=proof_anchor_panel,
        safety_flags={
            "local_only": True,
            "no_live_trading": True,
            "no_blockchain_writes": True,
            "proof_anchor_placeholder_only": True,
            "proof_anchor_panel_included": proof_anchor_panel is not None,
        },
        metadata={
            "bundle_formula_version": "public_dashboard_bundle_v1",
            "public_profile_source": "public_agent_profile_v1",
            "reward_mode": get_reward_mode().value,
            "reward_semantics": "points_only_non_monetary",
            "proof_anchor_panel_schema_version": (
                proof_anchor_panel.schema_version if proof_anchor_panel is not None else None
            ),
        },
    )

    payload = bundle.model_dump(mode="json")
    payload["bundle_hash"] = None
    bundle.bundle_hash = canonical_json_hash(payload)
    return bundle


def build_public_dashboard_bundle_manifest(
    *,
    bundle: PublicDashboardBundleV1,
    bundle_path: Path = DEFAULT_PUBLIC_DASHBOARD_BUNDLE_PATH,
    generated_at: datetime | None = None,
) -> PublicDashboardBundleManifestV1:
    ts = (generated_at or bundle.generated_at).astimezone(UTC).replace(microsecond=0)
    payload = {
        "schema_version": "agent_arena.public_dashboard_bundle_manifest.v1",
        "bundle_path": str(bundle_path),
        "profile_count": len(bundle.public_agent_profiles),
        "leaderboard_entry_count": len(bundle.public_leaderboard.entries),
        "bundle_hash": bundle.bundle_hash,
    }
    return PublicDashboardBundleManifestV1(
        generated_at=ts,
        bundle_path=str(bundle_path),
        profile_count=payload["profile_count"],
        leaderboard_entry_count=payload["leaderboard_entry_count"],
        bundle_hash=bundle.bundle_hash,
        manifest_hash=canonical_json_hash(payload),
    )


def export_public_dashboard_bundle(
    *,
    arena_lobby_state: ArenaLobbyStateV1,
    public_leaderboard: PublicLeaderboardV1,
    public_agent_profiles: list[PublicAgentProfileV1],
    scorecards: list[AgentPerformanceScorecardV1],
    timeline: AgentPerformanceTimelineV1,
    runtime_adapter_catalog: AgentRuntimeAdapterCatalogV1,
    proof_anchor_panel: ProofAnchorDashboardPanelV1 | None = None,
    bundle_path: Path = DEFAULT_PUBLIC_DASHBOARD_BUNDLE_PATH,
    manifest_path: Path = DEFAULT_PUBLIC_DASHBOARD_BUNDLE_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> PublicDashboardBundleBuildResultV1:
    bundle = build_public_dashboard_bundle(
        arena_lobby_state=arena_lobby_state,
        public_leaderboard=public_leaderboard,
        public_agent_profiles=public_agent_profiles,
        scorecards=scorecards,
        timeline=timeline,
        runtime_adapter_catalog=runtime_adapter_catalog,
        proof_anchor_panel=proof_anchor_panel,
        generated_at=generated_at,
    )
    manifest = build_public_dashboard_bundle_manifest(
        bundle=bundle,
        bundle_path=bundle_path,
        generated_at=generated_at,
    )

    bundle_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    bundle_path.write_text(json.dumps(bundle.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return PublicDashboardBundleBuildResultV1(bundle=bundle, manifest=manifest)
