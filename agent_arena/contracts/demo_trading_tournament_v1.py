from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DemoTradingTournament(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_tournament.v1"] = "agent_arena.demo_trading_tournament.v1"
    tournament_id: str = Field(min_length=3, max_length=128)
    tournament_name: str = Field(min_length=3, max_length=200)
    agent_ids: list[str] = Field(min_length=2)
    round_count: int = Field(ge=1)
    generated_at: datetime
    deterministic_mode: bool = True
    no_network_calls: bool = True
    no_live_trading: bool = True


class DemoTradingTournamentRound(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_tournament_round.v1"] = "agent_arena.demo_trading_tournament_round.v1"
    tournament_id: str = Field(min_length=3, max_length=128)
    round_id: str = Field(min_length=3, max_length=128)
    round_index: int = Field(ge=1)
    started_at: datetime
    ended_at: datetime
    markets: list[str] = Field(min_length=1)
    price_fixtures: dict[str, dict[str, str]]
    action_sequence_by_agent: dict[str, list[dict[str, str | None]]]


class DemoTradingTournamentAgentResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_tournament_agent_result.v1"] = (
        "agent_arena.demo_trading_tournament_agent_result.v1"
    )
    tournament_id: str = Field(min_length=3, max_length=128)
    round_id: str = Field(min_length=3, max_length=128)
    round_index: int = Field(ge=1)
    agent_id: str = Field(min_length=3, max_length=128)
    account_id: str = Field(min_length=3, max_length=128)
    final_equity: Decimal
    realized_pnl: Decimal
    max_drawdown_pct: float = Field(ge=0.0, le=1.0)
    risk_violations: int = Field(ge=0)
    consistency_score: Decimal
    drawdown_penalty: Decimal
    risk_penalty: Decimal
    base_score: Decimal
    total_score: Decimal
    disqualified: bool = False
    disqualification_reason: str | None = None
    result_sequence_number: int = Field(ge=1)
    previous_result_hash: str | None = Field(default=None, max_length=200)
    result_hash: str = Field(min_length=8, max_length=200)


class DemoTradingTournamentLeaderboardEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_tournament_leaderboard_entry.v1"] = (
        "agent_arena.demo_trading_tournament_leaderboard_entry.v1"
    )
    tournament_id: str = Field(min_length=3, max_length=128)
    rank: int = Field(ge=1)
    agent_id: str = Field(min_length=3, max_length=128)
    rounds_completed: int = Field(ge=0)
    cumulative_score: Decimal
    cumulative_final_equity: Decimal
    cumulative_realized_pnl: Decimal
    cumulative_risk_violations: int = Field(ge=0)
    worst_drawdown_pct: float = Field(ge=0.0, le=1.0)
    consistency_score: Decimal
    disqualified: bool = False


class DemoTradingTournamentSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_tournament_summary.v1"] = "agent_arena.demo_trading_tournament_summary.v1"
    tournament_id: str = Field(min_length=3, max_length=128)
    generated_at: datetime
    rounds_processed: int = Field(ge=1)
    agent_count: int = Field(ge=2)
    winner_agent_id: str = Field(min_length=3, max_length=128)
    winner_score: Decimal
    disqualified_agents: list[str] = Field(default_factory=list)
    result_count: int = Field(ge=1)
    leaderboard_count: int = Field(ge=1)
    deterministic_mode: bool = True
    no_keeta_calls: bool = True
    no_network_calls: bool = True
    no_live_trading: bool = True
