from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.contracts.reputation import AgentReputationV1


def test_reputation_contract_validates() -> None:
    row = AgentReputationV1(
        agent_id="agent_x",
        display_name="Agent X",
        reputation_score=42.0,
        reputation_tier="VERIFIED",
        performance_score=41.0,
        risk_score=58.0,
        consistency_score=37.0,
        stake_support_score=3.0,
        tournament_score=6.0,
        violation_penalty=0.0,
        completed_rounds=1,
        replay_stats={"present_in_replay_leaderboard": True},
        badges=["Registered Agent"],
        warnings=["reputation is v0/local only"],
        generated_at=datetime.now(UTC),
        disclaimers=["Local deterministic reputation v0 only."],
    )
    assert row.schema_version == "agent_arena.reputation.v1"
