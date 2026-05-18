from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AgentPerformanceScorecardMetricsV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_decisions: int = Field(ge=0)
    accepted_decisions: int = Field(ge=0)
    rejected_decisions: int = Field(ge=0)
    executed_local_simulations: int = Field(ge=0)
    execution_attempt_count: int = Field(ge=0)
    failed_or_rejected_executions: int = Field(ge=0)
    unsupported_or_unmatched_events: int = Field(ge=0)
    activity_score: float = Field(ge=0, le=100)
    execution_success_rate: float = Field(ge=0, le=1)
    rejection_rate: float = Field(ge=0, le=1)
    reliability_score: float = Field(ge=0, le=100)
    placeholder_performance_score: float = Field(ge=0, le=100)
    proof_readiness_flag: bool


class AgentPerformanceScorecardV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_performance_scorecard.v1"] = "agent_arena.agent_performance_scorecard.v1"
    scorecard_id: str = Field(min_length=3, max_length=128)
    generated_at: datetime
    agent_id: str = Field(min_length=3, max_length=128)
    source_timeline_hash: str = Field(min_length=8, max_length=200)
    metrics: AgentPerformanceScorecardMetricsV1
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class AgentPerformanceScorecardManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_performance_scorecard_manifest.v1"] = (
        "agent_arena.agent_performance_scorecard_manifest.v1"
    )
    generated_at: datetime
    scorecards_path: str
    scorecard_count: int = Field(ge=0)
    agent_ids: list[str] = Field(default_factory=list)
    source_timeline_hash: str = Field(min_length=8, max_length=200)
    source_timeline_entry_count: int = Field(ge=0)
    scorecards_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class AgentPerformanceScorecardBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_performance_scorecard_build_result.v1"] = (
        "agent_arena.agent_performance_scorecard_build_result.v1"
    )
    generated_at: datetime
    source_timeline_hash: str = Field(min_length=8, max_length=200)
    scorecards_hash: str = Field(min_length=8, max_length=200)
    scorecards: list[AgentPerformanceScorecardV1] = Field(default_factory=list)
    manifest: AgentPerformanceScorecardManifestV1
