from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator


class AgentAdmissionTier(str, Enum):
    TIER_0_LOCAL_DEMO = "TIER_0_LOCAL_DEMO"
    TIER_1_REGISTERED_SIGNED = "TIER_1_REGISTERED_SIGNED"
    TIER_2_VERIFIED_BUILDER = "TIER_2_VERIFIED_BUILDER"
    TIER_3_REWARD_ELIGIBLE = "TIER_3_REWARD_ELIGIBLE"
    TIER_4_INSTITUTIONAL_PARTNER = "TIER_4_INSTITUTIONAL_PARTNER"


class AgentAdmissionStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


class AgentAdmissionProfileV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_admission_profile.v1"] = "agent_arena.agent_admission_profile.v1"
    agent_id: str
    tier: AgentAdmissionTier
    status: AgentAdmissionStatus
    signed_identity_required: bool = True
    reward_eligible: bool = False

    @model_validator(mode="after")
    def _validate_reward_gate(self) -> "AgentAdmissionProfileV1":
        if self.tier == AgentAdmissionTier.TIER_0_LOCAL_DEMO and self.reward_eligible:
            raise ValueError("demo tier cannot be reward eligible")
        if self.tier in {AgentAdmissionTier.TIER_3_REWARD_ELIGIBLE, AgentAdmissionTier.TIER_4_INSTITUTIONAL_PARTNER} and not self.reward_eligible:
            raise ValueError("tier 3/4 must be reward eligible")
        return self
