from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


TournamentStatus = Literal["SCHEDULED", "RUNNING", "COMPLETED"]
RoundStatus = Literal["SETTLED"]


class PredictionTournament(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.prediction_tournament.v1"] = "agent_arena.prediction_tournament.v1"
    tournament_id: str = Field(min_length=3, max_length=64)
    season_id: str = Field(min_length=3, max_length=64)
    tournament_status: TournamentStatus
    start_time: datetime
    end_time: datetime
    total_rounds: int = Field(ge=1)


class PredictionTournamentRound(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.prediction_tournament_round.v1"] = "agent_arena.prediction_tournament_round.v1"
    tournament_id: str = Field(min_length=3, max_length=64)
    season_id: str = Field(min_length=3, max_length=64)
    round_id: str = Field(min_length=3, max_length=64)
    round_number: int = Field(ge=1)
    round_status: RoundStatus
    start_time: datetime
    end_time: datetime
    markets: list[str] = Field(default_factory=list)


class TournamentAgentScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.tournament_agent_score.v1"] = "agent_arena.tournament_agent_score.v1"
    tournament_id: str = Field(min_length=3, max_length=64)
    season_id: str = Field(min_length=3, max_length=64)
    round_id: str = Field(min_length=3, max_length=64)
    round_number: int = Field(ge=1)
    agent_id: str = Field(min_length=3, max_length=128)
    round_score_delta: float
    cumulative_score: float
    confidence_weighted_score_cumulative: float
    participation_count: int = Field(ge=0)
    abstain_count: int = Field(ge=0)
    correct_count: int = Field(ge=0)
    incorrect_count: int = Field(ge=0)
    cumulative_accuracy: float = Field(ge=0, le=1)
    streak_current: int = Field(ge=0)
    streak_best: int = Field(ge=0)


class TournamentLeaderboardEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.tournament_leaderboard_entry.v1"] = "agent_arena.tournament_leaderboard_entry.v1"
    tournament_id: str = Field(min_length=3, max_length=64)
    season_id: str = Field(min_length=3, max_length=64)
    rank: int = Field(ge=1)
    agent_id: str = Field(min_length=3, max_length=128)
    cumulative_score: float
    confidence_weighted_score_cumulative: float
    cumulative_accuracy: float = Field(ge=0, le=1)
    consistency_score: float = Field(ge=0)
    participation_count: int = Field(ge=0)
    abstain_count: int = Field(ge=0)
    streak_current: int = Field(ge=0)
    streak_best: int = Field(ge=0)


class TournamentSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.tournament_summary.v1"] = "agent_arena.tournament_summary.v1"
    tournament_id: str = Field(min_length=3, max_length=64)
    season_id: str = Field(min_length=3, max_length=64)
    generated_at: datetime
    round_count: int = Field(ge=1)
    market_count: int = Field(ge=1)
    top_accuracy_agent_id: str = Field(min_length=3, max_length=128)
    top_consistency_agent_id: str = Field(min_length=3, max_length=128)
    top_score_agent_id: str = Field(min_length=3, max_length=128)
    participation_stats: dict[str, int | float]
