from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.contracts.agent_performance_scorecard_v1 import AgentPerformanceScorecardMetricsV1, AgentPerformanceScorecardV1
from agent_arena.dashboard.public_leaderboard import build_public_leaderboard


def _scorecard(agent_id: str, total_decisions: int, reliability: float, activity: float) -> AgentPerformanceScorecardV1:
    return AgentPerformanceScorecardV1(
        scorecard_id=f"scorecard_{agent_id}",
        generated_at=datetime(2026, 5, 14, 0, 0, 0, tzinfo=UTC),
        agent_id=agent_id,
        source_timeline_hash="sha256:test_source",
        metrics=AgentPerformanceScorecardMetricsV1(
            total_decisions=total_decisions,
            accepted_decisions=max(0, total_decisions - 1),
            rejected_decisions=1 if total_decisions > 0 else 0,
            executed_local_simulations=max(0, total_decisions - 2),
            execution_attempt_count=max(1, total_decisions),
            failed_or_rejected_executions=1 if total_decisions > 0 else 0,
            unsupported_or_unmatched_events=0,
            activity_score=activity,
            execution_success_rate=0.8,
            rejection_rate=0.1 if total_decisions > 0 else 0.0,
            reliability_score=reliability,
            placeholder_performance_score=55.0,
            proof_readiness_flag=True,
        ),
        metadata={
            "admission_tier": "TIER_1_REGISTERED_SIGNED",
            "admission_status": "APPROVED",
            "signed_identity_required": True,
            "holdout_eligible": False,
        },
    )


def test_confidence_fields_present_and_insufficient_sample_defaults() -> None:
    lb = build_public_leaderboard(
        scorecards=[_scorecard("agent_low", total_decisions=4, reliability=65.0, activity=30.0)],
        source_scorecards_hash="sha256:test_hash",
        generated_at=datetime(2026, 5, 14, 0, 0, 0, tzinfo=UTC),
    )
    row = lb.entries[0]
    assert row.confidence_level == "insufficient_sample"
    assert row.sample_size == 4
    assert row.min_sample_size_met is False
    assert row.verified_display_eligible is False
    assert row.leaderboard_claim_level in {"experimental", "demo", "holdout_eligible"}


def test_verified_display_eligibility_requires_verified_category_and_sample() -> None:
    lb = build_public_leaderboard(
        scorecards=[
            _scorecard("agent_a", total_decisions=40, reliability=90.0, activity=70.0),
        ],
        source_scorecards_hash="sha256:test_hash",
        generated_at=datetime(2026, 5, 14, 0, 0, 0, tzinfo=UTC),
    )
    row = lb.entries[0]
    # This fixture uses holdout_eligible=False, so it must not become verified-display-eligible.
    assert row.verified_display_eligible is False
    assert row.verified_vs_experimental_flag == "experimental"


def test_public_entry_fields_are_backward_additive() -> None:
    lb = build_public_leaderboard(
        scorecards=[_scorecard("agent_b", total_decisions=12, reliability=72.0, activity=45.0)],
        source_scorecards_hash="sha256:test_hash",
        generated_at=datetime(2026, 5, 14, 0, 0, 0, tzinfo=UTC),
    )
    row = lb.entries[0]
    assert hasattr(row, "rank")
    assert hasattr(row, "placeholder_performance_score")
    assert hasattr(row, "confidence_reason")
