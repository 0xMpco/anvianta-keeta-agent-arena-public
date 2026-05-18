from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.agent_admission import AgentAdmissionStatus, AgentAdmissionTier
from agent_arena.contracts.leaderboard_segmentation import LeaderboardCategory, ReputationEligibilityStatus


class LeaderboardSplitEntryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.leaderboard_split_entry.v1"] = "agent_arena.leaderboard_split_entry.v1"
    agent_id: str = Field(min_length=3, max_length=128)
    display_name: str | None = Field(default=None, max_length=256)
    leaderboard_category: LeaderboardCategory
    eligibility_status: ReputationEligibilityStatus
    admission_tier: AgentAdmissionTier
    admission_status: AgentAdmissionStatus
    completed_rounds: int = Field(ge=0)
    signed_decision_ratio: float = Field(ge=0, le=1)
    commit_reveal_ratio: float = Field(ge=0, le=1)
    confidence_warning: str | None = None
    points_only_note: str = Field(min_length=8, max_length=300)
    public_visibility: bool


class LeaderboardSplitArtifactV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.leaderboard_split_artifact.v1"] = "agent_arena.leaderboard_split_artifact.v1"
    generated_at: datetime
    artifact_hash: str = Field(min_length=16, max_length=128)
    source_leaderboard_hash: str | None = Field(default=None, max_length=200)
    verified_entries: list[LeaderboardSplitEntryV1] = Field(default_factory=list)
    experimental_entries: list[LeaderboardSplitEntryV1] = Field(default_factory=list)
    internal_entries: list[LeaderboardSplitEntryV1] = Field(default_factory=list)
    research_entries: list[LeaderboardSplitEntryV1] = Field(default_factory=list)
    excluded_entries: list[LeaderboardSplitEntryV1] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    reward_policy_summary: str = Field(min_length=8, max_length=300)
    admission_policy_summary: str = Field(min_length=8, max_length=500)
    minimum_sample_policy_summary: str = Field(min_length=8, max_length=300)
