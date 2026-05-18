from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.contracts.agent_performance_scorecard_v1 import (
    AgentPerformanceScorecardMetricsV1,
    AgentPerformanceScorecardV1,
)
from agent_arena.contracts.leaderboard_segmentation import LeaderboardCategory
from agent_arena.dashboard.public_leaderboard import build_public_leaderboard


def _scorecard(agent_id: str, holdout_eligible: bool, holdout_status: str, holdout_reason: str | None) -> AgentPerformanceScorecardV1:
    return AgentPerformanceScorecardV1(
        scorecard_id=f"s_{agent_id}",
        generated_at=datetime(2026, 5, 14, 12, 0, tzinfo=UTC),
        agent_id=agent_id,
        source_timeline_hash="sha256:" + "f" * 64,
        metrics=AgentPerformanceScorecardMetricsV1(
            total_decisions=12,
            accepted_decisions=12,
            rejected_decisions=0,
            executed_local_simulations=12,
            execution_attempt_count=12,
            failed_or_rejected_executions=0,
            unsupported_or_unmatched_events=0,
            activity_score=90.0,
            execution_success_rate=1.0,
            rejection_rate=0.0,
            reliability_score=90.0,
            placeholder_performance_score=90.0,
            proof_readiness_flag=True,
        ),
        metadata={
            "holdout_eligible": holdout_eligible,
            "holdout_status": holdout_status,
            "holdout_manifest_hash": "sha256:" + "a" * 64,
            "holdout_reason": holdout_reason,
            "admission_tier": "TIER_2_VERIFIED_ADVANCED",
            "admission_status": "APPROVED",
            "signed_decision_ratio": 1.0,
            "commit_reveal_ratio": 1.0,
        },
    )


def test_public_leaderboard_marks_holdout_verified_and_non_verified_rows() -> None:
    leaderboard = build_public_leaderboard(
        scorecards=[
            _scorecard("agent_verified", True, "VERIFIED_ELIGIBLE", None),
            _scorecard("agent_non_verified", False, "EXPERIMENTAL_ONLY", "operator-trusted holdout metadata not satisfied"),
        ],
        source_scorecards_hash="sha256:" + "9" * 64,
        generated_at=datetime(2026, 5, 14, 12, 30, tzinfo=UTC),
    )
    by_id = {row.agent_id: row for row in leaderboard.entries}
    assert by_id["agent_verified"].holdout_eligible is True
    assert by_id["agent_verified"].leaderboard_visibility in {"PUBLIC_VERIFIED", "PUBLIC_EXPERIMENTAL"}
    assert by_id["agent_non_verified"].holdout_eligible is False
    assert by_id["agent_non_verified"].holdout_status == "EXPERIMENTAL_ONLY"
    assert by_id["agent_non_verified"].leaderboard_visibility == "PUBLIC_EXPERIMENTAL"
    assert by_id["agent_non_verified"].leaderboard_category != LeaderboardCategory.VERIFIED

