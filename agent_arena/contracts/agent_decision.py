from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AgentAction(str, Enum):
    NO_TRADE = "NO_TRADE"
    LONG = "LONG"
    SHORT = "SHORT"
    CLOSE = "CLOSE"


class AgentDecisionV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_decision.v1"] = "agent_arena.agent_decision.v1"
    agent_id: str = Field(min_length=3, max_length=128)
    context_id: str = Field(min_length=8)
    action: AgentAction
    confidence: float = Field(ge=0.0, le=1.0)
    target_exposure: float = Field(ge=-1.0, le=1.0)
    stop_loss_pct: float | None = Field(default=None, gt=0.0, le=1.0)
    take_profit_pct: float | None = Field(default=None, gt=0.0, le=5.0)
    reasoning: str = Field(min_length=1, max_length=2000)
    feature_refs_used: list[str] = Field(default_factory=list, max_length=64)
    created_at: datetime
    payload_hash: str | None = Field(default=None, min_length=16, max_length=128)
    signature: str | None = Field(default=None, min_length=16, max_length=512)
    public_key_id: str | None = Field(default=None, min_length=3, max_length=128)
    sdk_version: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def validate_exposure_direction(self) -> AgentDecisionV1:
        if self.action == AgentAction.NO_TRADE and self.target_exposure != 0:
            raise ValueError("NO_TRADE decisions must target zero exposure")
        if self.action == AgentAction.CLOSE and self.target_exposure != 0:
            raise ValueError("CLOSE decisions must target zero exposure")
        if self.action == AgentAction.LONG and self.target_exposure <= 0:
            raise ValueError("LONG decisions must use positive target_exposure")
        if self.action == AgentAction.SHORT and self.target_exposure >= 0:
            raise ValueError("SHORT decisions must use negative target_exposure")
        return self
