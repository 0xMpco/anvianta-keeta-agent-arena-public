from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LeaderboardScoreConfigV0:
    risk_violation_penalty_per_count: float = 5.0
    minimum_fill_count: int = 1
    minimum_trade_activity_rate: float = 0.05
    activity_bonus_weight: float = 0.35
    no_trade_penalty_weight: float = 0.10


def leaderboard_score_v0(*, net_pnl_pct: float, max_drawdown_pct: float, risk_violations: int, cfg: LeaderboardScoreConfigV0 | None = None) -> float:
    config = cfg or LeaderboardScoreConfigV0()
    penalty = float(risk_violations) * float(config.risk_violation_penalty_per_count)
    return float(net_pnl_pct) - float(max_drawdown_pct) - penalty


def activity_adjusted_score_v0(
    *,
    raw_score: float,
    trade_activity_rate: float,
    no_trade_rate: float,
    fill_count: int,
    cfg: LeaderboardScoreConfigV0 | None = None,
) -> float:
    config = cfg or LeaderboardScoreConfigV0()
    if fill_count < config.minimum_fill_count:
        return float(raw_score)
    # Mild preference for actual participation while preserving raw score visibility.
    participation_bonus = float(trade_activity_rate) * float(config.activity_bonus_weight)
    no_trade_penalty = float(no_trade_rate) * float(config.no_trade_penalty_weight)
    return float(raw_score) + participation_bonus - no_trade_penalty
