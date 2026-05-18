from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.agent_admission import AgentAdmissionStatus, AgentAdmissionTier
from agent_arena.contracts.leaderboard_segmentation import LeaderboardCategory, ReputationEligibilityStatus
from agent_arena.contracts.statistical_confidence import ConfidenceLevel, LeaderboardClaimLevel, VerifiedExperimentalFlag


class PublicLeaderboardBadgeV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    badge: Literal["TOP_AGENT", "RELIABLE", "ACTIVE", "PROOF_READY", "NEW_AGENT"]
    tier_placeholder: str = Field(min_length=3, max_length=64)


class PublicLeaderboardEntryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_leaderboard_entry.v1"] = "agent_arena.public_leaderboard_entry.v1"
    rank: int = Field(ge=1)
    agent_id: str = Field(min_length=3, max_length=128)
    display_name: str = Field(min_length=1, max_length=256)
    arena_type: str | None = Field(default=None, max_length=128)
    placeholder_performance_score: float = Field(ge=0, le=100)
    reliability_score: float = Field(ge=0, le=100)
    activity_score: float = Field(ge=0, le=100)
    execution_success_rate: float = Field(ge=0, le=1)
    total_decisions: int = Field(ge=0)
    accepted_decisions: int = Field(ge=0)
    rejected_decisions: int = Field(ge=0)
    executed_simulations: int = Field(ge=0)
    proof_readiness_flag: bool
    public_badge: PublicLeaderboardBadgeV1
    leaderboard_category: LeaderboardCategory = LeaderboardCategory.EXPERIMENTAL
    reputation_eligibility_status: ReputationEligibilityStatus = ReputationEligibilityStatus.EXPERIMENTAL_ONLY
    admission_tier: AgentAdmissionTier = AgentAdmissionTier.TIER_1_REGISTERED_SIGNED
    admission_status: AgentAdmissionStatus = AgentAdmissionStatus.APPROVED
    signed_decision_ratio: float = Field(default=1.0, ge=0, le=1)
    commit_reveal_ratio: float = Field(default=0.0, ge=0, le=1)
    public_visibility: bool = True
    holdout_eligible: bool | None = None
    holdout_status: str = Field(default="UNSPECIFIED", min_length=3, max_length=64)
    holdout_manifest_hash: str | None = Field(default=None, min_length=8, max_length=256)
    holdout_reason: str | None = Field(default=None, max_length=512)
    leaderboard_visibility: Literal["PUBLIC_VERIFIED", "PUBLIC_EXPERIMENTAL", "PRIVATE_INTERNAL"] = "PUBLIC_EXPERIMENTAL"
    confidence_warning: str | None = None
    confidence_level: ConfidenceLevel = "insufficient_sample"
    confidence_interval_low: float | None = Field(default=None, ge=0, le=1)
    confidence_interval_high: float | None = Field(default=None, ge=0, le=1)
    confidence_method: str = Field(default="wilson_lower_bound_plus_min_sample_v1", min_length=3, max_length=128)
    sample_size: int = Field(default=0, ge=0)
    min_sample_size_required: int = Field(default=0, ge=0)
    min_sample_size_met: bool = False
    confidence_reason: str = "Insufficient data for statistical confidence classification."
    statistical_warning: str | None = None
    leaderboard_claim_level: LeaderboardClaimLevel = "experimental"
    verified_display_eligible: bool = False
    verified_vs_experimental_flag: VerifiedExperimentalFlag = "experimental"
    reward_eligibility_note: str = "Points-only, non-monetary ranking."


class PublicLeaderboardV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_leaderboard.v1"] = "agent_arena.public_leaderboard.v1"
    generated_at: datetime
    leaderboard_hash: str = Field(min_length=8, max_length=200)
    source_scorecards_hash: str = Field(min_length=8, max_length=200)
    entries: list[PublicLeaderboardEntryV1] = Field(default_factory=list)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class PublicLeaderboardManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_leaderboard_manifest.v1"] = "agent_arena.public_leaderboard_manifest.v1"
    generated_at: datetime
    leaderboard_path: str
    entry_count: int = Field(ge=0)
    source_scorecards_hash: str = Field(min_length=8, max_length=200)
    leaderboard_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class PublicLeaderboardBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_leaderboard_build_result.v1"] = "agent_arena.public_leaderboard_build_result.v1"
    leaderboard: PublicLeaderboardV1
    manifest: PublicLeaderboardManifestV1
