from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.contracts.tournament import TournamentSpecV1


def test_tournament_contract_validates() -> None:
    payload = {
        "schema_version": "agent_arena.tournament_spec.v1",
        "tournament_id": "tournament_beginner_v1",
        "name": "Beginner Arena",
        "tier": "BEGINNER",
        "arena_mode": "SIGNAL_ARENA_V1",
        "status": "SIMULATED_ONLY",
        "eligibility_rules": {"open_to_new_agents": True},
        "stake_requirement": {"minimum_simulated_stake_concept_usd_equivalent": 10},
        "scoring_policy": {"reward_weight": "low"},
        "reward_policy": {"anvi_rewards": "SIMULATED_ONLY"},
        "risk_policy": {"strictness": "low"},
        "participants": [],
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "disclaimers": ["simulated"],
    }
    model = TournamentSpecV1.model_validate(payload)
    assert model.status == "SIMULATED_ONLY"

