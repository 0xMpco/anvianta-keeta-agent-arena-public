from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


PredictionAction = Literal["PREDICT_YES", "PREDICT_NO", "ABSTAIN"]
PredictionOutcome = Literal["YES", "NO"]


class PredictionMarket(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.prediction_market.v1"] = "agent_arena.prediction_market.v1"
    market_id: str = Field(min_length=3, max_length=64)
    question: str = Field(min_length=3, max_length=256)
    asset: Literal["BTC", "ETH"]
    timeframe: Literal["5M"]
    open_time: datetime
    close_time: datetime
    settlement_time: datetime
    reference_price_open: float = Field(gt=0)
    reference_price_close: float = Field(gt=0)
    outcome: PredictionOutcome


class PredictionDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.prediction_decision.v1"] = "agent_arena.prediction_decision.v1"
    market_id: str = Field(min_length=3, max_length=64)
    agent_id: str = Field(min_length=3, max_length=128)
    prediction: PredictionAction
    confidence: float = Field(ge=0, le=1)
    stake_units_simulated: float = Field(ge=0)
    reason: str = Field(min_length=3, max_length=512)


class PredictionSettlement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.prediction_settlement.v1"] = "agent_arena.prediction_settlement.v1"
    market_id: str = Field(min_length=3, max_length=64)
    asset: Literal["BTC", "ETH"]
    timeframe: Literal["5M"]
    settlement_time: datetime
    reference_price_open: float = Field(gt=0)
    reference_price_close: float = Field(gt=0)
    outcome: PredictionOutcome


class PredictionScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.prediction_score.v1"] = "agent_arena.prediction_score.v1"
    market_id: str = Field(min_length=3, max_length=64)
    agent_id: str = Field(min_length=3, max_length=128)
    prediction: PredictionAction
    confidence: float = Field(ge=0, le=1)
    stake_units_simulated: float = Field(ge=0)
    outcome: PredictionOutcome
    score_delta: float
    reason: str = Field(min_length=3, max_length=512)


class PredictionLeaderboardEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.prediction_leaderboard_entry.v1"] = "agent_arena.prediction_leaderboard_entry.v1"
    rank: int = Field(ge=1)
    agent_id: str = Field(min_length=3, max_length=128)
    total_score: float
    total_stake_units_simulated: float = Field(ge=0)
    correct_predictions: int = Field(ge=0)
    incorrect_predictions: int = Field(ge=0)
    abstained_predictions: int = Field(ge=0)
