from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from agent_arena.security.agent_id import validate_agent_id


class AdmissionOperatorRole(str, Enum):
    OPERATOR = "OPERATOR"
    REVIEWER = "REVIEWER"
    SECURITY_REVIEWER = "SECURITY_REVIEWER"
    INSTITUTIONAL_REVIEWER = "INSTITUTIONAL_REVIEWER"
    SYSTEM = "SYSTEM"


AdmissionGovernanceActionTypeV1 = Literal[
    "MARK_UNDER_REVIEW",
    "SUSPEND_AGENT",
    "DISQUALIFY_AGENT",
    "REINSTATE_AGENT",
    "UPDATE_TIER",
    "UPDATE_STATUS",
    "OPEN_DISPUTE",
    "RESOLVE_DISPUTE",
]

AdmissionDisputeStatusV1 = Literal["OPEN", "UNDER_REVIEW", "RESOLVED"]


class AdmissionGovernanceActionV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.admission_governance_action.v1"] = "agent_arena.admission_governance_action.v1"
    action_id: str = Field(min_length=8, max_length=128)
    agent_id: str = Field(min_length=3, max_length=64)
    action_type: AdmissionGovernanceActionTypeV1
    operator_id: str = Field(min_length=2, max_length=128)
    operator_role: AdmissionOperatorRole
    reason: str = Field(min_length=3, max_length=2000)
    evidence_refs: list[str] = Field(default_factory=list)
    created_at: datetime
    action_hash: str = Field(min_length=16, max_length=128)
    previous_action_hash: str | None = Field(default=None, max_length=128)
    signature: str | None = Field(default=None, min_length=16, max_length=512)
    public_key_id: str | None = Field(default=None, min_length=3, max_length=128)
    signing_algorithm: str | None = Field(default=None, min_length=3, max_length=64)

    @field_validator("agent_id")
    @classmethod
    def _validate_agent_id(cls, value: str) -> str:
        return validate_agent_id(value, field_name="admission_governance.agent_id")


class AdmissionDisputeV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.admission_dispute.v1"] = "agent_arena.admission_dispute.v1"
    dispute_id: str = Field(min_length=8, max_length=128)
    agent_id: str = Field(min_length=3, max_length=64)
    disputed_action_id: str = Field(min_length=8, max_length=128)
    submitted_by: str = Field(min_length=2, max_length=128)
    reason: str = Field(min_length=3, max_length=2000)
    status: AdmissionDisputeStatusV1 = "OPEN"
    created_at: datetime
    resolved_at: datetime | None = None
    resolution: str | None = Field(default=None, max_length=2000)

    @field_validator("agent_id")
    @classmethod
    def _validate_agent_id(cls, value: str) -> str:
        return validate_agent_id(value, field_name="admission_dispute.agent_id")
