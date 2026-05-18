from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.agent_performance_scorecard_v1 import (
    AgentPerformanceScorecardMetricsV1,
    AgentPerformanceScorecardV1,
)
from agent_arena.dashboard.public_leaderboard import (
    build_public_leaderboard,
    build_public_leaderboard_manifest,
    export_public_leaderboard,
)


def _scorecard(
    *,
    agent_id: str,
    score: float,
    reliability: float,
    activity: float,
    exec_success_rate: float,
    proof_ready: bool,
    total_decisions: int,
    accepted_decisions: int,
    rejected_decisions: int,
    executed_simulations: int,
) -> AgentPerformanceScorecardV1:
    return AgentPerformanceScorecardV1(
        scorecard_id=f"scorecard_{agent_id}",
        generated_at=datetime(2026, 5, 8, 22, 50, 0, tzinfo=UTC),
        agent_id=agent_id,
        source_timeline_hash="sha256:scorecard_source_hash",
        metrics=AgentPerformanceScorecardMetricsV1(
            total_decisions=total_decisions,
            accepted_decisions=accepted_decisions,
            rejected_decisions=rejected_decisions,
            executed_local_simulations=executed_simulations,
            execution_attempt_count=max(executed_simulations, 1),
            failed_or_rejected_executions=0,
            unsupported_or_unmatched_events=0,
            activity_score=activity,
            execution_success_rate=exec_success_rate,
            rejection_rate=0.0,
            reliability_score=reliability,
            placeholder_performance_score=score,
            proof_readiness_flag=proof_ready,
        ),
        metadata={},
    )


def _scorecards() -> list[AgentPerformanceScorecardV1]:
    return [
        _scorecard(
            agent_id="agent_bravo",
            score=90.0,
            reliability=70.0,
            activity=30.0,
            exec_success_rate=0.9,
            proof_ready=False,
            total_decisions=8,
            accepted_decisions=8,
            rejected_decisions=0,
            executed_simulations=7,
        ),
        _scorecard(
            agent_id="agent_alpha",
            score=90.0,
            reliability=70.0,
            activity=30.0,
            exec_success_rate=0.8,
            proof_ready=False,
            total_decisions=7,
            accepted_decisions=7,
            rejected_decisions=0,
            executed_simulations=6,
        ),
        _scorecard(
            agent_id="agent_charlie",
            score=90.0,
            reliability=70.0,
            activity=20.0,
            exec_success_rate=0.5,
            proof_ready=False,
            total_decisions=6,
            accepted_decisions=6,
            rejected_decisions=0,
            executed_simulations=5,
        ),
        _scorecard(
            agent_id="agent_delta",
            score=80.0,
            reliability=85.0,
            activity=10.0,
            exec_success_rate=0.4,
            proof_ready=False,
            total_decisions=5,
            accepted_decisions=5,
            rejected_decisions=0,
            executed_simulations=4,
        ),
        _scorecard(
            agent_id="agent_echo",
            score=70.0,
            reliability=40.0,
            activity=50.0,
            exec_success_rate=0.6,
            proof_ready=False,
            total_decisions=5,
            accepted_decisions=4,
            rejected_decisions=1,
            executed_simulations=3,
        ),
        _scorecard(
            agent_id="agent_foxtrot",
            score=60.0,
            reliability=20.0,
            activity=10.0,
            exec_success_rate=0.2,
            proof_ready=True,
            total_decisions=3,
            accepted_decisions=2,
            rejected_decisions=1,
            executed_simulations=1,
        ),
        _scorecard(
            agent_id="agent_golf",
            score=10.0,
            reliability=10.0,
            activity=10.0,
            exec_success_rate=0.0,
            proof_ready=False,
            total_decisions=1,
            accepted_decisions=0,
            rejected_decisions=1,
            executed_simulations=0,
        ),
    ]


def test_leaderboard_ranks_agents_deterministically() -> None:
    rows = _scorecards()
    a = build_public_leaderboard(
        scorecards=rows,
        source_scorecards_hash="sha256:scorecards_hash",
        generated_at=datetime(2026, 5, 8, 22, 51, 0, tzinfo=UTC),
    )
    b = build_public_leaderboard(
        scorecards=rows,
        source_scorecards_hash="sha256:scorecards_hash",
        generated_at=datetime(2026, 5, 8, 22, 51, 0, tzinfo=UTC),
    )
    assert [entry.agent_id for entry in a.entries] == [entry.agent_id for entry in b.entries]
    assert [entry.rank for entry in a.entries] == [1, 2, 3, 4, 5, 6, 7]


def test_tie_break_by_reliability_activity_agent_id() -> None:
    leaderboard = build_public_leaderboard(
        scorecards=_scorecards(),
        source_scorecards_hash="sha256:scorecards_hash",
        generated_at=datetime(2026, 5, 8, 22, 52, 0, tzinfo=UTC),
    )
    # Score ties among alpha/bravo/charlie; reliability tie; activity tie on alpha/bravo; agent_id resolves final tie.
    assert [entry.agent_id for entry in leaderboard.entries[:3]] == ["agent_alpha", "agent_bravo", "agent_charlie"]


def test_badges_assigned_deterministically() -> None:
    leaderboard = build_public_leaderboard(
        scorecards=_scorecards(),
        source_scorecards_hash="sha256:scorecards_hash",
        generated_at=datetime(2026, 5, 8, 22, 53, 0, tzinfo=UTC),
    )
    by_agent = {entry.agent_id: entry for entry in leaderboard.entries}
    assert by_agent["agent_alpha"].public_badge.badge == "TOP_AGENT"
    assert by_agent["agent_delta"].public_badge.badge == "RELIABLE"
    assert by_agent["agent_echo"].public_badge.badge == "ACTIVE"
    assert by_agent["agent_foxtrot"].public_badge.badge == "PROOF_READY"
    assert by_agent["agent_golf"].public_badge.badge == "NEW_AGENT"


def test_manifest_hash_is_deterministic(tmp_path: Path) -> None:
    built = export_public_leaderboard(
        scorecards=_scorecards(),
        source_scorecards_hash="sha256:scorecards_hash",
        leaderboard_path=tmp_path / "public_leaderboard.json",
        manifest_path=tmp_path / "public_leaderboard_manifest.json",
        generated_at=datetime(2026, 5, 8, 22, 54, 0, tzinfo=UTC),
    )
    a = build_public_leaderboard_manifest(
        leaderboard=built.leaderboard,
        leaderboard_path=tmp_path / "public_leaderboard.json",
        generated_at=datetime(2026, 5, 8, 22, 54, 0, tzinfo=UTC),
    )
    b = build_public_leaderboard_manifest(
        leaderboard=built.leaderboard,
        leaderboard_path=tmp_path / "public_leaderboard.json",
        generated_at=datetime(2026, 5, 8, 22, 54, 0, tzinfo=UTC),
    )
    assert a.manifest_hash == b.manifest_hash
