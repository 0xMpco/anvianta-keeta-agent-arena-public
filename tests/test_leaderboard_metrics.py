from __future__ import annotations

from agent_arena.reputation.metrics import LeaderboardScoreConfigV0, leaderboard_score_v0


def test_leaderboard_score_v0_formula() -> None:
    cfg = LeaderboardScoreConfigV0(risk_violation_penalty_per_count=5.0)
    score = leaderboard_score_v0(net_pnl_pct=2.0, max_drawdown_pct=1.0, risk_violations=1, cfg=cfg)
    assert score == -4.0

