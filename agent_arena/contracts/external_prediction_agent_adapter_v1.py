from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ExternalPredictionAction = Literal["PREDICT_YES", "PREDICT_NO", "ABSTAIN"]


class ExternalPredictionAgentMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.external_prediction_agent_metadata.v1"] = (
        "agent_arena.external_prediction_agent_metadata.v1"
    )
    adapter_id: str = Field(min_length=3, max_length=128)
    agent_id: str = Field(min_length=3, max_length=128)
    display_name: str = Field(min_length=3, max_length=128)
    adapter_version: str = Field(min_length=1, max_length=32)
    deterministic_local_only: bool
    stateless_interface: bool
    network_access_required: bool
    description: str = Field(min_length=3, max_length=512)


class ExternalPredictionAgentContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.external_prediction_agent_context.v1"] = (
        "agent_arena.external_prediction_agent_context.v1"
    )
    context_id: str = Field(min_length=3, max_length=128)
    tournament_id: str = Field(min_length=3, max_length=64)
    season_id: str = Field(min_length=3, max_length=64)
    round_id: str = Field(min_length=3, max_length=64)
    round_number: int = Field(ge=1)
    market_id: str = Field(min_length=3, max_length=64)
    market_question: str = Field(min_length=3, max_length=256)
    deterministic_decision_time: datetime


class ExternalPredictionAgentDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.external_prediction_agent_decision.v1"] = (
        "agent_arena.external_prediction_agent_decision.v1"
    )
    prediction: ExternalPredictionAction
    confidence: float = Field(ge=0, le=1)
    reasoning_summary: str | None = Field(default=None, max_length=256)


class ExternalPredictionAgentResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.external_prediction_agent_result.v1"] = (
        "agent_arena.external_prediction_agent_result.v1"
    )
    adapter_id: str = Field(min_length=3, max_length=128)
    agent_id: str = Field(min_length=3, max_length=128)
    context_id: str = Field(min_length=3, max_length=128)
    decision: ExternalPredictionAgentDecision
    predicted_at: datetime
    deterministic_timestamp: bool
