from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.agent_performance_scorecard_v1 import AgentPerformanceScorecardV1
from agent_arena.contracts.agent_performance_timeline_v1 import AgentPerformanceTimelineV1
from agent_arena.contracts.agent_registration_v1 import AgentRegistrationSnapshotV1
from agent_arena.contracts.agent_runtime_adapter_v1 import AgentRuntimeAdapterCatalogV1
from agent_arena.contracts.proof_anchor_dashboard_panel_v1 import ProofAnchorDashboardPanelV1
from agent_arena.contracts.public_agent_profile_v1 import PublicAgentProfileV1
from agent_arena.contracts.public_leaderboard_v1 import PublicLeaderboardV1
from agent_arena.dashboard.arena_lobby import build_arena_lobby_state
from agent_arena.dashboard.public_dashboard_bundle import (
    build_public_dashboard_bundle,
    build_public_dashboard_bundle_manifest,
    export_public_dashboard_bundle,
)
from scripts.run_agent_performance_scorecard_demo import run_agent_performance_scorecard_demo
from scripts.run_agent_performance_timeline_demo import run_agent_performance_timeline_demo
from scripts.run_agent_registration_demo import run_agent_registration_demo
from scripts.run_agent_runtime_adapter_catalog_demo import run_agent_runtime_adapter_catalog_demo
from scripts.run_public_agent_profile_demo import run_public_agent_profile_demo
from scripts.run_public_leaderboard_demo import run_public_leaderboard_demo
from scripts.run_proof_anchor_dashboard_panel_demo import run_proof_anchor_dashboard_panel_demo


def _build_sources(tmp_path: Path):
    registration_payload = run_agent_registration_demo()
    registration_snapshot = AgentRegistrationSnapshotV1.model_validate(registration_payload["snapshot"])
    arena_lobby_state = build_arena_lobby_state(registration_snapshot=registration_snapshot)

    runtime_adapter_payload = run_agent_runtime_adapter_catalog_demo()
    runtime_adapter_catalog = AgentRuntimeAdapterCatalogV1.model_validate(runtime_adapter_payload["catalog"])

    timeline_payload = run_agent_performance_timeline_demo(
        timeline_path=tmp_path / "timeline.json",
        manifest_path=tmp_path / "timeline_manifest.json",
    )
    timeline = AgentPerformanceTimelineV1.model_validate(timeline_payload["timeline"])

    scorecard_payload = run_agent_performance_scorecard_demo(
        scorecards_path=tmp_path / "scorecards.json",
        manifest_path=tmp_path / "scorecards_manifest.json",
    )
    scorecards = [AgentPerformanceScorecardV1.model_validate(row) for row in scorecard_payload["scorecards"]]

    leaderboard_payload = run_public_leaderboard_demo(
        leaderboard_path=tmp_path / "leaderboard.json",
        manifest_path=tmp_path / "leaderboard_manifest.json",
    )
    leaderboard = PublicLeaderboardV1.model_validate(leaderboard_payload["leaderboard"])

    profiles_payload = run_public_agent_profile_demo(
        profiles_path=tmp_path / "profiles.json",
        manifest_path=tmp_path / "profiles_manifest.json",
    )
    profiles = [PublicAgentProfileV1.model_validate(row) for row in profiles_payload["profiles"]]

    proof_anchor_panel_payload = run_proof_anchor_dashboard_panel_demo(
        panel_path=tmp_path / "proof_anchor_panel.json",
        manifest_path=tmp_path / "proof_anchor_panel_manifest.json",
    )
    proof_anchor_panel = ProofAnchorDashboardPanelV1.model_validate(proof_anchor_panel_payload["panel"])

    return {
        "arena_lobby_state": arena_lobby_state,
        "runtime_adapter_catalog": runtime_adapter_catalog,
        "timeline": timeline,
        "scorecards": scorecards,
        "leaderboard": leaderboard,
        "profiles": profiles,
        "proof_anchor_panel": proof_anchor_panel,
    }


def test_bundle_includes_arena_lobby(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    bundle = build_public_dashboard_bundle(
        arena_lobby_state=src["arena_lobby_state"],
        public_leaderboard=src["leaderboard"],
        public_agent_profiles=src["profiles"],
        scorecards=src["scorecards"],
        timeline=src["timeline"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        proof_anchor_panel=src["proof_anchor_panel"],
    )
    assert bundle.arena_lobby_state.schema_version == "agent_arena.arena_lobby_state.v1"


def test_bundle_includes_leaderboard(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    bundle = build_public_dashboard_bundle(
        arena_lobby_state=src["arena_lobby_state"],
        public_leaderboard=src["leaderboard"],
        public_agent_profiles=src["profiles"],
        scorecards=src["scorecards"],
        timeline=src["timeline"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        proof_anchor_panel=src["proof_anchor_panel"],
    )
    assert bundle.public_leaderboard.schema_version == "agent_arena.public_leaderboard.v1"


def test_bundle_includes_public_agent_profiles(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    bundle = build_public_dashboard_bundle(
        arena_lobby_state=src["arena_lobby_state"],
        public_leaderboard=src["leaderboard"],
        public_agent_profiles=src["profiles"],
        scorecards=src["scorecards"],
        timeline=src["timeline"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        proof_anchor_panel=src["proof_anchor_panel"],
    )
    assert len(bundle.public_agent_profiles) >= 1


def test_bundle_includes_scorecard_and_timeline_summaries(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    bundle = build_public_dashboard_bundle(
        arena_lobby_state=src["arena_lobby_state"],
        public_leaderboard=src["leaderboard"],
        public_agent_profiles=src["profiles"],
        scorecards=src["scorecards"],
        timeline=src["timeline"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        proof_anchor_panel=src["proof_anchor_panel"],
    )
    assert "scorecard_agent_count" in bundle.scorecards_summary
    assert "timeline_hash" in bundle.timeline_summary


def test_bundle_safety_flags_present_and_true(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    bundle = build_public_dashboard_bundle(
        arena_lobby_state=src["arena_lobby_state"],
        public_leaderboard=src["leaderboard"],
        public_agent_profiles=src["profiles"],
        scorecards=src["scorecards"],
        timeline=src["timeline"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        proof_anchor_panel=src["proof_anchor_panel"],
    )
    assert bundle.safety_flags["local_only"] is True
    assert bundle.safety_flags["no_live_trading"] is True
    assert bundle.safety_flags["no_blockchain_writes"] is True
    assert bundle.safety_flags["proof_anchor_placeholder_only"] is True
    assert bundle.safety_flags["proof_anchor_panel_included"] is True


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    built = export_public_dashboard_bundle(
        arena_lobby_state=src["arena_lobby_state"],
        public_leaderboard=src["leaderboard"],
        public_agent_profiles=src["profiles"],
        scorecards=src["scorecards"],
        timeline=src["timeline"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        proof_anchor_panel=src["proof_anchor_panel"],
        bundle_path=tmp_path / "public_bundle.json",
        manifest_path=tmp_path / "public_bundle_manifest.json",
        generated_at=datetime(2026, 5, 8, 23, 21, 0, tzinfo=UTC),
    )
    a = build_public_dashboard_bundle_manifest(
        bundle=built.bundle,
        bundle_path=tmp_path / "public_bundle.json",
        generated_at=datetime(2026, 5, 8, 23, 21, 0, tzinfo=UTC),
    )
    b = build_public_dashboard_bundle_manifest(
        bundle=built.bundle,
        bundle_path=tmp_path / "public_bundle.json",
        generated_at=datetime(2026, 5, 8, 23, 21, 0, tzinfo=UTC),
    )
    assert a.manifest_hash == b.manifest_hash


def test_bundle_includes_proof_anchor_panel_with_ui_status(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    bundle = build_public_dashboard_bundle(
        arena_lobby_state=src["arena_lobby_state"],
        public_leaderboard=src["leaderboard"],
        public_agent_profiles=src["profiles"],
        scorecards=src["scorecards"],
        timeline=src["timeline"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        proof_anchor_panel=src["proof_anchor_panel"],
    )
    assert bundle.proof_anchor_panel is not None
    assert bundle.proof_anchor_panel.status.ui_status in {
        "BLOCKED",
        "NEEDS_HUMAN_REVIEW",
        "READY_FOR_TESTNET_REVIEW",
        "PLACEHOLDER_ONLY",
        "SAFE_LOCAL_ONLY",
    }


def test_bundle_proof_anchor_panel_includes_safety_and_no_submit(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    bundle = build_public_dashboard_bundle(
        arena_lobby_state=src["arena_lobby_state"],
        public_leaderboard=src["leaderboard"],
        public_agent_profiles=src["profiles"],
        scorecards=src["scorecards"],
        timeline=src["timeline"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        proof_anchor_panel=src["proof_anchor_panel"],
    )
    assert bundle.proof_anchor_panel is not None
    assert bundle.proof_anchor_panel.no_submit_confirmation is True
    assert bundle.proof_anchor_panel.safety_flags_summary


def test_bundle_proof_anchor_panel_includes_next_recommended_action(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    bundle = build_public_dashboard_bundle(
        arena_lobby_state=src["arena_lobby_state"],
        public_leaderboard=src["leaderboard"],
        public_agent_profiles=src["profiles"],
        scorecards=src["scorecards"],
        timeline=src["timeline"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        proof_anchor_panel=src["proof_anchor_panel"],
    )
    assert bundle.proof_anchor_panel is not None
    assert bundle.proof_anchor_panel.next_recommended_action.action_key
