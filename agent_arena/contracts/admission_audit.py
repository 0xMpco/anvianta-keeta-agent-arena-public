from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from agent_arena.contracts.agent_admission import AgentAdmissionStatus, AgentAdmissionTier
from agent_arena.security.agent_id import validate_agent_id


AdmissionAuditEventTypeV1 = Literal[
    "admission_profile_created",
    "tier_changed",
    "status_changed",
    "agent_suspended",
    "agent_reinstated",
    "agent_under_review",
    "agent_disqualified",
]


class AdmissionAuditEventV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.admission_audit_event.v1"] = "agent_arena.admission_audit_event.v1"
    event_id: str = Field(min_length=8, max_length=128)
    event_type: AdmissionAuditEventTypeV1
    agent_id: str = Field(min_length=3, max_length=64)
    previous_tier: AgentAdmissionTier | None = None
    new_tier: AgentAdmissionTier | None = None
    previous_status: AgentAdmissionStatus | None = None
    new_status: AgentAdmissionStatus | None = None
    reason: str | None = Field(default=None, max_length=1000)
    occurred_at: datetime
    event_hash: str = Field(min_length=16, max_length=128)
    previous_event_hash: str | None = Field(default=None, max_length=128)

    @field_validator("agent_id")
    @classmethod
    def _validate_agent_id(cls, value: str) -> str:
        return validate_agent_id(value, field_name="agent_id")
