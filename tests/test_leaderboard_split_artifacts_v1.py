from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1, AgentAdmissionStatus, AgentAdmissionTier
from agent_arena.contracts.agent_performance_scorecard_v1 import AgentPerformanceScorecardMetricsV1, AgentPerformanceScorecardV1
from agent_arena.dashboard.leaderboard_split import build_leaderboard_split_artifact
from agent_arena.dashboard.public_leaderboard import build_public_leaderboard
from agent_arena.registration.admission_registry import AdmissionRegistryV1
from agent_arena.storage.local_jsonl import LocalFileStorage


def _scorecard(agent_id: str, total_decisions: int, metadata: dict | None = None) -> AgentPerformanceScorecardV1:
    return AgentPerformanceScorecardV1(
        scorecard_id=f"score_{agent_id}",
        generated_at=datetime(2026, 5, 14, 10, 0, 0, tzinfo=UTC),
        agent_id=agent_id,
        source_timeline_hash="sha256:" + "a" * 64,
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
            activity_score=75.0,
            placeholder_performance_score=82.0,
            proof_readiness_flag=True,
        ),
        metadata=metadata or {},
    )


def _registry(tmp_path):
    storage = LocalFileStorage(tmp_path)
    registry = AdmissionRegistryV1(tmp_path / "admission_registry_v1.json", audit_log_path=tmp_path / "admission_audit_v1.jsonl", storage=storage)
    registry.register_admission_profile(
        AgentAdmissionProfileV1(
            agent_id="verified_agent",
            tier=AgentAdmissionTier.TIER_2_VERIFIED_BUILDER,
            status=AgentAdmissionStatus.APPROVED,
            signed_identity_required=True,
            reward_eligible=False,
        )
    )
    registry.register_admission_profile(
        AgentAdmissionProfileV1(
            agent_id="low_sample_agent",
            tier=AgentAdmissionTier.TIER_2_VERIFIED_BUILDER,
            status=AgentAdmissionStatus.APPROVED,
            signed_identity_required=True,
            reward_eligible=False,
        )
    )
    registry.register_admission_profile(
        AgentAdmissionProfileV1(
            agent_id="disqualified_agent",
            tier=AgentAdmissionTier.TIER_3_REWARD_ELIGIBLE,
            status=AgentAdmissionStatus.REJECTED,
            signed_identity_required=True,
            reward_eligible=True,
        )
    )
    return registry


def test_artifact_hash_deterministic(tmp_path) -> None:
    registry = _registry(tmp_path)
    leaderboard = build_public_leaderboard(
        scorecards=[_scorecard("verified_agent", 40)],
        source_scorecards_hash="sha256:" + "b" * 64,
        generated_at=datetime(2026, 5, 14, 10, 1, 0, tzinfo=UTC),
        admission_registry=registry,
    )
    a = build_leaderboard_split_artifact(public_leaderboard=leaderboard, generated_at=datetime(2026, 5, 14, 10, 2, 0, tzinfo=UTC))
    b = build_leaderboard_split_artifact(public_leaderboard=leaderboard, generated_at=datetime(2026, 5, 14, 10, 3, 0, tzinfo=UTC))
    assert a.artifact_hash == b.artifact_hash


def test_low_sample_agent_goes_experimental(tmp_path) -> None:
    registry = _registry(tmp_path)
    leaderboard = build_public_leaderboard(
        scorecards=[_scorecard("low_sample_agent", 3)],
        source_scorecards_hash="sha256:" + "c" * 64,
        admission_registry=registry,
    )
    artifact = build_leaderboard_split_artifact(public_leaderboard=leaderboard)
    assert len(artifact.experimental_entries) == 1
    assert artifact.experimental_entries[0].agent_id == "low_sample_agent"


def test_verified_eligible_agent_goes_verified(tmp_path) -> None:
    registry = _registry(tmp_path)
    leaderboard = build_public_leaderboard(
        scorecards=[_scorecard("verified_agent", 50, {"commit_reveal_ratio": 1.0, "signed_decision_ratio": 1.0})],
        source_scorecards_hash="sha256:" + "d" * 64,
        admission_registry=registry,
    )
    artifact = build_leaderboard_split_artifact(public_leaderboard=leaderboard)
    assert len(artifact.verified_entries) == 1
    assert artifact.verified_entries[0].agent_id == "verified_agent"


def test_disqualified_agent_goes_excluded(tmp_path) -> None:
    registry = _registry(tmp_path)
    leaderboard = build_public_leaderboard(
        scorecards=[_scorecard("disqualified_agent", 60)],
        source_scorecards_hash="sha256:" + "e" * 64,
        admission_registry=registry,
    )
    artifact = build_leaderboard_split_artifact(public_leaderboard=leaderboard)
    assert len(artifact.excluded_entries) == 1
    assert artifact.excluded_entries[0].agent_id == "disqualified_agent"


def test_reward_policy_summary_points_only() -> None:
    leaderboard = build_public_leaderboard(scorecards=[_scorecard("agent_1", 4)], source_scorecards_hash="sha256:" + "f" * 64)
    artifact = build_leaderboard_split_artifact(public_leaderboard=leaderboard)
    assert "points-only" in artifact.reward_policy_summary.lower()


def test_artifact_includes_limitations_and_warnings() -> None:
    leaderboard = build_public_leaderboard(scorecards=[_scorecard("agent_2", 4)], source_scorecards_hash="sha256:" + "0" * 64)
    artifact = build_leaderboard_split_artifact(public_leaderboard=leaderboard)
    assert len(artifact.warnings) > 0
    assert len(artifact.limitations) > 0
