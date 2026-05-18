from __future__ import annotations

from pathlib import Path

from agent_arena.kernel.dashboard_export import build_dashboard_state
from agent_arena.kernel.reputation import build_reputation_profiles


ROOT = Path(__file__).resolve().parents[1]


def test_reputation_engine_scoring_and_warnings() -> None:
    payload = build_reputation_profiles(
        replay_leaderboard_path=ROOT / "runtime" / "replay_runs" / "replay_leaderboard_v1.json",
        stakes_path=ROOT / "runtime" / "token" / "sample_agent_stakes_v1.json",
        tournaments_path=ROOT / "runtime" / "tournaments" / "tournament_preview_v1.json",
        agents_path=ROOT / "runtime" / "agents" / "agents_v1.json",
        replay_round_result_path=ROOT / "runtime" / "replay_runs" / "replay_round_result_v1.json",
    )
    assert payload["status"] == "LOCAL_V0_ONLY"
    profiles = payload["profiles"]
    assert profiles

    by_agent = {row["agent_id"]: row for row in profiles}
    assert by_agent["sdk_momentum_agent"]["stake_support_score"] <= 12.0
    assert "simulated stake only" in by_agent["sdk_momentum_agent"]["warnings"]
    assert "insufficient trading activity" in by_agent["sdk_no_trade_agent"]["warnings"]
    assert "Capital Preservation" in by_agent["sdk_no_trade_agent"]["badges"]
    assert by_agent["sdk_momentum_agent"]["tournament_score"] > 0
    assert any("no_trade behavior dominates" in w for w in by_agent["sdk_no_trade_agent"]["warnings"])


def test_dashboard_includes_reputation_preview() -> None:
    state = build_dashboard_state(
        agents_path=ROOT / "runtime" / "agents" / "agents_v1.json",
        leaderboard_path=ROOT / "runtime" / "leaderboard" / "leaderboard_v1.json",
        decisions_path=ROOT / "runtime" / "decisions" / "decisions_v1.jsonl",
        paper_round_result_path=ROOT / "runtime" / "paper_ledger" / "paper_round_result_v1.json",
        round_manifest_path=ROOT / "runtime" / "arena_rounds" / "round_manifest_v1.json",
        manifest_chain_validation_path=ROOT / "runtime" / "arena_rounds" / "manifest_chain_validation_v1.json",
        sdk_demo_result_path=ROOT / "runtime" / "sdk_demo" / "sdk_demo_result_v1.json",
        replay_window_metadata_path=ROOT / "runtime" / "contexts" / "replay_window_metadata_v1.json",
        replay_decisions_path=ROOT / "runtime" / "decisions" / "replay_decisions_v1.jsonl",
        replay_orders_path=ROOT / "runtime" / "replay_runs" / "orders_replay_v1.jsonl",
        replay_fills_path=ROOT / "runtime" / "replay_runs" / "fills_replay_v1.jsonl",
        replay_leaderboard_path=ROOT / "runtime" / "replay_runs" / "replay_leaderboard_v1.json",
        replay_round_result_path=ROOT / "runtime" / "replay_runs" / "replay_round_result_v1.json",
        keeta_anchor_event_path=ROOT / "runtime" / "keeta" / "keeta_anchor_event_v1.json",
        token_utility_spec_path=ROOT / "runtime" / "token" / "token_utility_spec_v1.json",
        token_stakes_preview_path=ROOT / "runtime" / "token" / "sample_agent_stakes_v1.json",
        tournament_preview_path=ROOT / "runtime" / "tournaments" / "tournament_preview_v1.json",
        reputation_profiles_path=ROOT / "runtime" / "reputation" / "agent_reputation_profiles_v1.json",
    )
    assert "reputation_preview" in state.model_dump(mode="json")
    payload = state.model_dump(mode="json")
    assert "activity_aware_leaderboard" in payload
    assert "demo_agent_strategies" in payload
