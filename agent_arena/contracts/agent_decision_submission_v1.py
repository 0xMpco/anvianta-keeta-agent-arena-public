from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.agent_registration_v1 import ArenaTypeV1


class AgentDecisionSubmissionStatusV1(str, Enum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


class AgentDecisionPayloadSummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str
    payload_keys: list[str] = Field(default_factory=list)
    payload_size_bytes: int = Field(ge=0)


class AgentDecisionValidationErrorV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    field: str | None = None


class AgentDecisionSubmissionRequestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_decision_submission_request.v1"] = "agent_arena.agent_decision_submission_request.v1"
    agent_id: str = Field(min_length=3, max_length=128)
    arena_type: ArenaTypeV1
    enrollment_id: str = Field(min_length=6, max_length=128)
    decision_id: str = Field(min_length=3, max_length=128)
    decision_timestamp: datetime
    decision_payload: dict[str, Any]
    protocol_version: str = Field(min_length=1, max_length=32)
    demo_session_ref: str | None = Field(default=None, max_length=256)


class AgentDecisionSubmissionRecordV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_decision_submission_record.v1"] = "agent_arena.agent_decision_submission_record.v1"
    submission_record_id: str
    submission_hash: str
    status: AgentDecisionSubmissionStatusV1
    agent_id: str
    arena_type: ArenaTypeV1
    enrollment_id: str
    decision_id: str
    decision_timestamp: datetime
    protocol_version: str
    demo_session_ref: str | None = None
    payload_summary: AgentDecisionPayloadSummaryV1
    created_at: datetime


class AgentDecisionSubmissionResponseV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_decision_submission_response.v1"] = "agent_arena.agent_decision_submission_response.v1"
    accepted: bool
    status: AgentDecisionSubmissionStatusV1
    record: AgentDecisionSubmissionRecordV1
    validation_errors: list[AgentDecisionValidationErrorV1] = Field(default_factory=list)
    next_recommended_action: str
