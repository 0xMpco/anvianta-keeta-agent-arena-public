from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


AgentPerformanceEventTypeV1 = Literal[
    "DECISION_ONLY",
    "EXECUTION_ATTEMPT",
    "EXECUTED",
    "REJECTED",
    "UNMATCHED_EXECUTION",
]


class AgentPerformanceTimelineEntryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_performance_timeline_entry.v1"] = (
        "agent_arena.agent_performance_timeline_entry.v1"
    )
    timeline_entry_id: str = Field(min_length=3, max_length=128)
    sequence_number: int = Field(ge=1)
    agent_id: str = Field(min_length=3, max_length=128)
    enrollment_id: str = Field(min_length=3, max_length=128)
    arena_type: str = Field(min_length=3, max_length=128)
    decision_id: str = Field(min_length=3, max_length=128)
    decision_status: str = Field(min_length=3, max_length=128)
    execution_status: str | None = Field(default=None, max_length=128)
    submission_record_hash: str | None = Field(default=None, max_length=200)
    execution_result_hash: str | None = Field(default=None, max_length=200)
    intake_ledger_entry_hash: str | None = Field(default=None, max_length=200)
    execution_ledger_entry_hash: str | None = Field(default=None, max_length=200)
    created_at: datetime
    event_type: AgentPerformanceEventTypeV1
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentPerformanceTimelineSummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: str
    total_decisions: int = Field(ge=0)
    accepted_decisions: int = Field(ge=0)
    rejected_decisions: int = Field(ge=0)
    executed_count: int = Field(ge=0)
    execution_attempts: int = Field(ge=0)
    unmatched_executions: int = Field(ge=0)
    routed_placeholders: int = Field(ge=0)
    performance_placeholder: dict[str, Any] = Field(default_factory=dict)


class AgentPerformanceTimelineV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_performance_timeline.v1"] = "agent_arena.agent_performance_timeline.v1"
    generated_at: datetime
    timeline_hash: str = Field(min_length=8, max_length=200)
    entries: list[AgentPerformanceTimelineEntryV1] = Field(default_factory=list)
    per_agent_summaries: list[AgentPerformanceTimelineSummaryV1] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentPerformanceTimelineManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_performance_timeline_manifest.v1"] = (
        "agent_arena.agent_performance_timeline_manifest.v1"
    )
    generated_at: datetime
    timeline_path: str
    entry_count: int = Field(ge=0)
    agent_count: int = Field(ge=0)
    event_type_counts: dict[str, int] = Field(default_factory=dict)
    warning_count: int = Field(ge=0)
    timeline_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class AgentPerformanceTimelineBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_performance_timeline_build_result.v1"] = (
        "agent_arena.agent_performance_timeline_build_result.v1"
    )
    timeline: AgentPerformanceTimelineV1
    manifest: AgentPerformanceTimelineManifestV1
