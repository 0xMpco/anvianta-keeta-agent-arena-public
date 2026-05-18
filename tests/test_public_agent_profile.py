from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.agent_connection_v1 import AgentHandshakeResponseV1
from agent_arena.contracts.agent_performance_scorecard_v1 import AgentPerformanceScorecardV1
from agent_arena.contracts.agent_performance_timeline_v1 import AgentPerformanceTimelineV1
from agent_arena.contracts.agent_registration_v1 import AgentRegistrationSnapshotV1
from agent_arena.contracts.agent_runtime_adapter_v1 import AgentRuntimeAdapterCatalogV1
from agent_arena.contracts.public_leaderboard_v1 import PublicLeaderboardV1
from agent_arena.dashboard.public_agent_profile import (
    build_public_agent_profile_manifest,
    build_public_agent_profiles,
    export_public_agent_profiles,
)
from scripts.run_agent_connection_handshake_demo import run_agent_connection_handshake_demo
from scripts.run_agent_performance_scorecard_demo import run_agent_performance_scorecard_demo
from scripts.run_agent_performance_timeline_demo import run_agent_performance_timeline_demo
from scripts.run_agent_registration_demo import run_agent_registration_demo
from scripts.run_agent_runtime_adapter_catalog_demo import run_agent_runtime_adapter_catalog_demo
from scripts.run_public_leaderboard_demo import run_public_leaderboard_demo


def _build_sources(tmp_path: Path):
    registration_payload = run_agent_registration_demo()
    registration_snapshot = AgentRegistrationSnapshotV1.model_validate(registration_payload["snapshot"])

    adapter_payload = run_agent_runtime_adapter_catalog_demo()
    runtime_adapter_catalog = AgentRuntimeAdapterCatalogV1.model_validate(adapter_payload["catalog"])

    handshake_payload = run_agent_connection_handshake_demo()
    handshake_responses = [AgentHandshakeResponseV1.model_validate(row["response"]) for row in handshake_payload["results"]]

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
    source_scorecards_hash = str(scorecard_payload["manifest"]["scorecards_hash"])

    leaderboard_payload = run_public_leaderboard_demo(
        leaderboard_path=tmp_path / "leaderboard.json",
        manifest_path=tmp_path / "leaderboard_manifest.json",
    )
    leaderboard = PublicLeaderboardV1.model_validate(leaderboard_payload["leaderboard"])

    return {
        "registration_snapshot": registration_snapshot,
        "runtime_adapter_catalog": runtime_adapter_catalog,
        "handshake_responses": handshake_responses,
        "timeline": timeline,
        "scorecards": scorecards,
        "source_scorecards_hash": source_scorecards_hash,
        "leaderboard": leaderboard,
    }


def test_profiles_include_registered_agents(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    profiles = build_public_agent_profiles(
        registration_snapshot=src["registration_snapshot"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        timeline=src["timeline"],
        scorecards=src["scorecards"],
        leaderboard=src["leaderboard"],
        handshake_responses=src["handshake_responses"],
    )
    profile_ids = {row.agent_id for row in profiles}
    registered_ids = {row.agent_id for row in src["registration_snapshot"].agents}
    assert registered_ids.issubset(profile_ids)


def test_profile_includes_runtime_adapter_summary(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    profiles = build_public_agent_profiles(
        registration_snapshot=src["registration_snapshot"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        timeline=src["timeline"],
        scorecards=src["scorecards"],
        leaderboard=src["leaderboard"],
        handshake_responses=src["handshake_responses"],
    )
    openclaw = next(row for row in profiles if row.agent_id == "agent_openclaw_demo")
    assert openclaw.summary.runtime_adapter_display_name == "OpenClaw Runtime Adapter"
    assert openclaw.runtime_adapter_summary.get("handshake_required") is True


def test_profile_includes_scorecard_metrics(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    profiles = build_public_agent_profiles(
        registration_snapshot=src["registration_snapshot"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        timeline=src["timeline"],
        scorecards=src["scorecards"],
        leaderboard=src["leaderboard"],
        handshake_responses=src["handshake_responses"],
    )
    with_metrics = [row for row in profiles if row.scorecard_metrics is not None]
    assert len(with_metrics) >= 1


def test_profile_includes_leaderboard_rank_and_badges(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    profiles = build_public_agent_profiles(
        registration_snapshot=src["registration_snapshot"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        timeline=src["timeline"],
        scorecards=src["scorecards"],
        leaderboard=src["leaderboard"],
        handshake_responses=src["handshake_responses"],
    )
    ranked = [row for row in profiles if row.current_leaderboard_rank is not None]
    assert len(ranked) >= 1
    assert any(len(row.badges) >= 1 for row in ranked)


def test_recent_timeline_entries_are_capped_and_deterministic(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    a = build_public_agent_profiles(
        registration_snapshot=src["registration_snapshot"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        timeline=src["timeline"],
        scorecards=src["scorecards"],
        leaderboard=src["leaderboard"],
        handshake_responses=src["handshake_responses"],
        recent_timeline_entry_limit=2,
        generated_at=datetime(2026, 5, 8, 23, 1, 0, tzinfo=UTC),
    )
    b = build_public_agent_profiles(
        registration_snapshot=src["registration_snapshot"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        timeline=src["timeline"],
        scorecards=src["scorecards"],
        leaderboard=src["leaderboard"],
        handshake_responses=src["handshake_responses"],
        recent_timeline_entry_limit=2,
        generated_at=datetime(2026, 5, 8, 23, 1, 0, tzinfo=UTC),
    )
    for row in a:
        assert len(row.recent_timeline_entries) <= 2
    assert [row.profile_hash for row in a] == [row.profile_hash for row in b]


def test_manifest_hash_deterministic(tmp_path: Path) -> None:
    src = _build_sources(tmp_path)
    built = export_public_agent_profiles(
        registration_snapshot=src["registration_snapshot"],
        runtime_adapter_catalog=src["runtime_adapter_catalog"],
        timeline=src["timeline"],
        scorecards=src["scorecards"],
        source_scorecards_hash=src["source_scorecards_hash"],
        leaderboard=src["leaderboard"],
        handshake_responses=src["handshake_responses"],
        profiles_path=tmp_path / "public_agent_profiles.json",
        manifest_path=tmp_path / "public_agent_profile_manifest.json",
        generated_at=datetime(2026, 5, 8, 23, 2, 0, tzinfo=UTC),
    )
    a = build_public_agent_profile_manifest(
        profiles=built.profiles,
        profiles_hash=built.profiles_hash,
        source_timeline_hash=src["timeline"].timeline_hash,
        source_scorecards_hash=src["source_scorecards_hash"],
        source_leaderboard_hash=src["leaderboard"].leaderboard_hash,
        profiles_path=tmp_path / "public_agent_profiles.json",
        generated_at=datetime(2026, 5, 8, 23, 2, 0, tzinfo=UTC),
    )
    b = build_public_agent_profile_manifest(
        profiles=built.profiles,
        profiles_hash=built.profiles_hash,
        source_timeline_hash=src["timeline"].timeline_hash,
        source_scorecards_hash=src["source_scorecards_hash"],
        source_leaderboard_hash=src["leaderboard"].leaderboard_hash,
        profiles_path=tmp_path / "public_agent_profiles.json",
        generated_at=datetime(2026, 5, 8, 23, 2, 0, tzinfo=UTC),
    )
    assert a.manifest_hash == b.manifest_hash
