from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from agent_arena.security.agent_id import validate_agent_id


class CommitRevealAuditVerificationStatusV1(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"


class CommitRevealAuditArtifactV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.commit_reveal_audit_artifact.v1"] = "agent_arena.commit_reveal_audit_artifact.v1"
    generated_at: datetime
    round_id: str = Field(min_length=1, max_length=128)
    context_window_id: str = Field(min_length=1, max_length=256)
    commitment_id: str = Field(min_length=8, max_length=128)
    agent_id: str = Field(min_length=3, max_length=64)
    public_key_id: str = Field(min_length=3, max_length=128)
    commitment_hash: str = Field(min_length=16, max_length=128)
    reveal_payload_hash: str = Field(min_length=16, max_length=128)
    signed_decision_payload_hash: str = Field(min_length=16, max_length=128)
    verification_status: CommitRevealAuditVerificationStatusV1
    failure_reason: str | None = Field(default=None, max_length=500)
    verifier_version: str = Field(min_length=1, max_length=64)
    artifact_hash: str = Field(min_length=16, max_length=128)

    @field_validator("agent_id")
    @classmethod
    def _validate_agent_id(cls, value: str) -> str:
        return validate_agent_id(value, field_name="agent_id")
