from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from agent_arena.security.agent_id import validate_agent_id


class KeyAuditEventV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.key_audit_event.v1"] = "agent_arena.key_audit_event.v1"
    event_id: str = Field(min_length=8, max_length=128)
    event_type: Literal["key_registered", "key_rotated", "key_revoked", "key_status_changed"]
    agent_id: str = Field(min_length=3, max_length=64)
    public_key_id: str = Field(min_length=3, max_length=128)
    occurred_at: datetime
    previous_status: str | None = Field(default=None, max_length=32)
    new_status: str | None = Field(default=None, max_length=32)
    previous_event_hash: str | None = Field(default=None, max_length=128)
    event_hash: str = Field(min_length=16, max_length=128)

    @field_validator("agent_id")
    @classmethod
    def _validate_agent_id(cls, value: str) -> str:
        return validate_agent_id(value, field_name="agent_id")
