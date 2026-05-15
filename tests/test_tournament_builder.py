from __future__ import annotations

from pathlib import Path

from agent_arena.kernel.tournament import build_tournament_preview


ROOT = Path(__file__).resolve().parents[1]


def test_tournament_builder_outputs_all_tiers_and_rules() -> None:
    payload = build_tournament_preview(
        stakes_path=ROOT / "runtime" / "token" / "sample_agent_stakes_v1.json",
        replay_leaderboard_path=ROOT / "runtime" / "replay_runs" / "replay_leaderboard_v1.json",
        agents_path=ROOT / "runtime" / "agents" / "agents_v1.json",
    )
    tiers = [row["tier"] for row in payload["tiers"]]
    assert tiers == ["BEGINNER", "RANKED", "ELITE", "CHAMPIONSHIP"]
    assert all(row["status"] == "SIMULATED_ONLY" for row in payload["tiers"])
    assert "SIMULATED_ONLY" in str(payload["tiers"][0]["reward_policy"])
    assert "spam" in str(payload["tiers"][0]["stake_requirement"]).lower() or "stake" in str(payload["tiers"][0]["stake_requirement"]).lower()
    assert payload["status"] == "SIMULATED_ONLY"


def test_eligibility_uses_stake_and_replay_presence() -> None:
    payload = build_tournament_preview(
        stakes_path=ROOT / "runtime" / "token" / "sample_agent_stakes_v1.json",
        replay_leaderboard_path=ROOT / "runtime" / "replay_runs" / "replay_leaderboard_v1.json",
        agents_path=ROOT / "runtime" / "agents" / "agents_v1.json",
    )
    by_agent = {row["agent_id"]: row for row in payload["eligible_agents"]}
    assert "RANKED" in by_agent["sdk_momentum_agent"]["eligible_tournaments"]
    assert any("replay leaderboard presence" in reason for reason in by_agent["sdk_momentum_agent"]["reasons"])

