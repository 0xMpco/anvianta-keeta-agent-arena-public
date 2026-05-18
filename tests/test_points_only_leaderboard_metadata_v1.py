from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.contracts.agent_performance_scorecard_v1 import (
    AgentPerformanceScorecardMetricsV1,
    AgentPerformanceScorecardV1,
)
from agent_arena.dashboard.public_leaderboard import build_public_leaderboard


def _scorecard(agent_id: str, total_decisions: int, metadata: dict | None = None) -> AgentPerformanceScorecardV1:
    return AgentPerformanceScorecardV1(
        scorecard_id=f"score_{agent_id}",
        generated_at=datetime.now(UTC),
        agent_id=agent_id,
        source_timeline_hash="sha256:" + "b" * 64,
        metrics=AgentPerformanceScorecardMetricsV1(
            total_decisions=total_decisions,
            accepted_decisions=total_decisions,
            rejected_decisions=0,
            executed_local_simulations=total_decisions,
            execution_attempt_count=total_decisions,
            failed_or_rejected_executions=0,
            unsupported_or_unmatched_events=0,
            execution_success_rate=1.0,
            rejection_rate=0.0,
            reliability_score=80.0,
            activity_score=80.0,
            placeholder_performance_score=80.0,
            proof_readiness_flag=True,
        ),
        metadata=metadata or {},
    )


def test_leaderboard_metadata_labels_points_only_state() -> None:
    lb = build_public_leaderboard(scorecards=[_scorecard("agt1", 5)], source_scorecards_hash="sha256:" + "a" * 64)
    assert lb.metadata["reward_mode"] == "DEMO_POINTS_ONLY"
    assert lb.metadata["leaderboard_semantics"] == "points_only_non_monetary"


def test_low_sample_agent_is_experimental() -> None:
    lb = build_public_leaderboard(scorecards=[_scorecard("agt1", 3)], source_scorecards_hash="sha256:" + "a" * 64)
    assert lb.entries[0].leaderboard_category.value == "EXPERIMENTAL"
    assert lb.entries[0].reputation_eligibility_status.value in {"INSUFFICIENT_SAMPLE", "EXPERIMENTAL_ONLY"}
