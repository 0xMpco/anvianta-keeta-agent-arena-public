from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


AgentType = Literal["prediction", "demo_trading", "external_runner"]
VerificationStatus = Literal["validated", "pending", "rejected", "unknown"]


class PublicAgentProfileUnified(BaseModel):
    """Unified read-only public profile for any agent across modules."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_agent_profile_unified.v1"] = (
        "agent_arena.public_agent_profile_unified.v1"
    )
    agent_id: str = Field(min_length=3, max_length=128)
    agent_name: str = Field(min_length=1, max_length=128)
    agent_type: AgentType
    tournaments_joined: int = Field(ge=0)
    validated_submissions: int = Field(ge=0)
    best_score: float
    proof_export_status: Literal["available", "pending", "missing"]
    last_run_at: datetime | None
    public_verification_status: VerificationStatus
    strategy_type: str | None = Field(default=None, max_length=64)
    author_name: str | None = Field(default=None, max_length=128)


class PublicAgentProfilesLatest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_agent_profiles_latest.v1"] = (
        "agent_arena.public_agent_profiles_latest.v1"
    )
    generated_at: datetime
    profile_count: int = Field(ge=0)
    profiles: list[PublicAgentProfileUnified]
