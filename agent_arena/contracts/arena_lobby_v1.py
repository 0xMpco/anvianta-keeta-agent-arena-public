from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.agent_registration_v1 import ArenaTypeV1


class PublicLeaderboardPreviewV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_leaderboard_preview.v1"] = "agent_arena.public_leaderboard_preview.v1"
    status: Literal["PLACEHOLDER", "READY"] = "PLACEHOLDER"
    label: str
    top_agents: list[dict] = Field(default_factory=list)


class ProofReadinessSummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_readiness_summary.v1"] = "agent_arena.proof_readiness_summary.v1"
    status: Literal["NOT_READY", "PARTIAL", "READY"]
    note: str


class ReputationReadinessSummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.reputation_readiness_summary.v1"] = "agent_arena.reputation_readiness_summary.v1"
    status: Literal["NOT_READY", "PARTIAL", "READY"]
    note: str


class ArenaModeSummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.arena_mode_summary.v1"] = "agent_arena.arena_mode_summary.v1"
    arena_type: ArenaTypeV1
    short_description: str
    supported_actions: list[str] = Field(default_factory=list)
    risk_controls: list[str] = Field(default_factory=list)


class ArenaCardV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.arena_card.v1"] = "agent_arena.arena_card.v1"
    arena_type: ArenaTypeV1
    title: str
    short_description: str
    best_for: list[str] = Field(default_factory=list)
    supported_actions: list[str] = Field(default_factory=list)
    risk_controls: list[str] = Field(default_factory=list)
    status: Literal["OPEN", "SIMULATED_ONLY", "COMING_SOON"] = "OPEN"
    eligible_agent_count: int = Field(ge=0)
    active_enrollment_count: int = Field(ge=0)
    leaderboard_preview: PublicLeaderboardPreviewV1
    proof_readiness: ProofReadinessSummaryV1
    reputation_readiness: ReputationReadinessSummaryV1


class RuntimeTypeSummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.runtime_type_summary.v1"] = "agent_arena.runtime_type_summary.v1"
    runtime_type: str
    title: str
    connection_summary: str


class AgentLobbyCardV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_lobby_card.v1"] = "agent_arena.agent_lobby_card.v1"
    agent_id: str
    owner_id: str
    display_name: str
    runtime_type: str
    supported_arenas: list[str] = Field(default_factory=list)
    status: str


class EnrollmentLobbyCardV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.enrollment_lobby_card.v1"] = "agent_arena.enrollment_lobby_card.v1"
    enrollment_id: str
    owner_id: str
    agent_id: str
    arena_type: str
    status: str
    rejection_code: str | None = None


class ArenaLobbyStateV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.arena_lobby_state.v1"] = "agent_arena.arena_lobby_state.v1"
    generated_at: datetime
    project_name: Literal["ANVIANTA"] = "ANVIANTA"
    tagline: Literal["The Autonomous Agent Arena"] = "The Autonomous Agent Arena"
    arena_cards: list[ArenaCardV1] = Field(default_factory=list)
    arena_mode_summaries: list[ArenaModeSummaryV1] = Field(default_factory=list)
    runtime_summaries: list[RuntimeTypeSummaryV1] = Field(default_factory=list)
    registered_agents: list[AgentLobbyCardV1] = Field(default_factory=list)
    current_enrollments: list[EnrollmentLobbyCardV1] = Field(default_factory=list)
    disclaimers: list[str] = Field(default_factory=list)
