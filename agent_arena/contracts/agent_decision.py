from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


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
    signing_algorithm: str | None = Field(default=None, min_length=3, max_length=64)
    sdk_version: str | None = Field(default=None, max_length=64)

    @field_validator("action", mode="before")
    @classmethod
    def normalize_action_aliases(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        raw = value.strip().upper()
        aliases = {
            "BUY": "LONG",
            "OPEN_LONG": "LONG",
            "SELL": "SHORT",
            "OPEN_SHORT": "SHORT",
            "HOLD": "NO_TRADE",
        }
        return aliases.get(raw, raw)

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
        signed_fields_present = any([self.signature, self.public_key_id, self.payload_hash, self.signing_algorithm])
        if signed_fields_present and self.signing_algorithm not in {"ED25519", "LEGACY_UNSIGNED_DEMO_ONLY"}:
            raise ValueError("signing_algorithm must be ED25519 or LEGACY_UNSIGNED_DEMO_ONLY when signature envelope is present")
        if self.signing_algorithm == "ED25519" and (not self.signature or not self.public_key_id or not self.payload_hash):
            raise ValueError("ED25519 decisions must include signature, public_key_id, and payload_hash")
        if self.signing_algorithm == "LEGACY_UNSIGNED_DEMO_ONLY" and self.signature:
            raise ValueError("LEGACY_UNSIGNED_DEMO_ONLY decisions must not include signature")
        return self
