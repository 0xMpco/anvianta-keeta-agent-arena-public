from __future__ import annotations

from pathlib import Path

from agent_arena.kernel.reputation import build_reputation_profiles


ROOT = Path(__file__).resolve().parents[1]


def test_reputation_activity_warnings_and_badges() -> None:
    payload = build_reputation_profiles(
        replay_leaderboard_path=ROOT / "runtime" / "replay_runs" / "replay_leaderboard_v1.json",
        stakes_path=ROOT / "runtime" / "token" / "sample_agent_stakes_v1.json",
        tournaments_path=ROOT / "runtime" / "tournaments" / "tournament_preview_v1.json",
        agents_path=ROOT / "runtime" / "agents" / "agents_v1.json",
        replay_round_result_path=ROOT / "runtime" / "replay_runs" / "replay_round_result_v1.json",
    )
    by_agent = {row["agent_id"]: row for row in payload["profiles"]}
    no_trade = by_agent["sdk_no_trade_agent"]
    assert "insufficient trading activity" in no_trade["warnings"]
    assert "Capital Preservation" in no_trade["badges"]
    assert "NOT_A_TRADING_WINNER" in no_trade["replay_stats"].get("activity_labels", [])
