from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrategySimilarityPairV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.strategy_similarity_pair.v1"] = "agent_arena.strategy_similarity_pair.v1"
    agent_a: str = Field(min_length=3, max_length=128)
    agent_b: str = Field(min_length=3, max_length=128)
    overlap_count: int = Field(ge=0)
    matching_action_ratio: float = Field(ge=0, le=1)
    same_timing_ratio: float = Field(ge=0, le=1)
    correlation_hint: float = Field(ge=0, le=1)
    suspicion_level: Literal["LOW", "MEDIUM", "HIGH"]
    reasons: list[str] = Field(default_factory=list)


class StrategySimilarityReportV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.strategy_similarity_report.v1"] = "agent_arena.strategy_similarity_report.v1"
    generated_at: datetime
    artifact_hash: str = Field(min_length=16, max_length=128)
    analyzed_agents_count: int = Field(ge=0)
    analyzed_decisions_count: int = Field(ge=0)
    pairs: list[StrategySimilarityPairV1] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
