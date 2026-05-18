from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RewardModeV1(str, Enum):
    DEMO_POINTS_ONLY = "DEMO_POINTS_ONLY"
    VERIFIED_NON_MONETARY = "VERIFIED_NON_MONETARY"
    FUTURE_DEFINED = "FUTURE_DEFINED"


class RewardPolicyV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.reward_policy.v1"] = "agent_arena.reward_policy.v1"
    reward_mode: RewardModeV1 = RewardModeV1.DEMO_POINTS_ONLY
    token_rewards_enabled: bool = False
    external_payouts_enabled: bool = False
    notes: list[str] = Field(default_factory=list)
    restrictions: list[str] = Field(default_factory=list)
