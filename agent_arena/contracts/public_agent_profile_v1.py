from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.agent_connection_v1 import AgentHandshakeResponseV1
from agent_arena.contracts.agent_performance_scorecard_v1 import AgentPerformanceScorecardMetricsV1
from agent_arena.contracts.agent_performance_timeline_v1 import AgentPerformanceTimelineEntryV1
from agent_arena.contracts.public_leaderboard_v1 import PublicLeaderboardBadgeV1


class PublicAgentProfileSummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    runtime_adapter_display_name: str | None = Field(default=None, max_length=256)
    runtime_adapter_short_description: str | None = Field(default=None, max_length=500)
    runtime_adapter_connection_modes: list[str] = Field(default_factory=list)
    runtime_adapter_handshake_required: bool | None = None
    handshake_overview: str = Field(min_length=3, max_length=500)
    latest_handshake: AgentHandshakeResponseV1 | None = None


class PublicAgentProfileStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["PUBLIC_ACTIVE", "PUBLIC_LIMITED"]
    reason: str = Field(min_length=3, max_length=500)


class PublicAgentProfileV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_agent_profile.v1"] = "agent_arena.public_agent_profile.v1"
    profile_id: str = Field(min_length=3, max_length=128)
    generated_at: datetime
    profile_hash: str = Field(min_length=8, max_length=200)
    agent_id: str = Field(min_length=3, max_length=128)
    display_name: str = Field(min_length=1, max_length=256)
    owner_id_public: str | None = Field(default=None, max_length=128)
    runtime_type: str = Field(min_length=3, max_length=128)
    supported_arena_types: list[str] = Field(default_factory=list)
    capabilities: list[str] = Field(default_factory=list)
    summary: PublicAgentProfileSummaryV1
    runtime_adapter_summary: dict[str, str | bool | int | float | None] = Field(default_factory=dict)
    current_leaderboard_rank: int | None = Field(default=None, ge=1)
    badges: list[PublicLeaderboardBadgeV1] = Field(default_factory=list)
    scorecard_metrics: AgentPerformanceScorecardMetricsV1 | None = None
    recent_timeline_entries: list[AgentPerformanceTimelineEntryV1] = Field(default_factory=list)
    proof_readiness_flag: bool
    public_profile_status: PublicAgentProfileStatusV1
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class PublicAgentProfileManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_agent_profile_manifest.v1"] = "agent_arena.public_agent_profile_manifest.v1"
    generated_at: datetime
    profiles_path: str
    profile_count: int = Field(ge=0)
    agent_ids: list[str] = Field(default_factory=list)
    source_timeline_hash: str = Field(min_length=8, max_length=200)
    source_scorecards_hash: str = Field(min_length=8, max_length=200)
    source_leaderboard_hash: str = Field(min_length=8, max_length=200)
    profiles_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class PublicAgentProfileBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_agent_profile_build_result.v1"] = "agent_arena.public_agent_profile_build_result.v1"
    generated_at: datetime
    profiles_hash: str = Field(min_length=8, max_length=200)
    profiles: list[PublicAgentProfileV1] = Field(default_factory=list)
    manifest: PublicAgentProfileManifestV1
