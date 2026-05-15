from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LeaderboardScoreConfigV0:
    risk_violation_penalty_per_count: float = 5.0


def leaderboard_score_v0(*, net_pnl_pct: float, max_drawdown_pct: float, risk_violations: int, cfg: LeaderboardScoreConfigV0 | None = None) -> float:
    config = cfg or LeaderboardScoreConfigV0()
    penalty = float(risk_violations) * float(config.risk_violation_penalty_per_count)
    return float(net_pnl_pct) - float(max_drawdown_pct) - penalty

