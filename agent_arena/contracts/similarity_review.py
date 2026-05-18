from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from agent_arena.security.agent_id import validate_agent_id

SimilarityReviewCaseStatusV1 = Literal[
    "OPEN",
    "UNDER_REVIEW",
    "RESOLVED_NO_ACTION",
    "RESOLVED_MONITOR",
    "RESOLVED_ESCALATED",
]

SimilarityReviewerDecisionV1Decision = Literal[
    "NO_ACTION",
    "MONITOR",
    "ESCALATE_TO_GOVERNANCE",
]


class SimilarityReviewCaseV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.similarity_review_case.v1"] = "agent_arena.similarity_review_case.v1"
    case_id: str = Field(min_length=8, max_length=128)
    agent_a: str = Field(min_length=3, max_length=64)
    agent_b: str = Field(min_length=3, max_length=64)
    source_report_hash: str = Field(min_length=16, max_length=128)
    suspicion_level: Literal["LOW", "MEDIUM", "HIGH"]
    reasons: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    status: SimilarityReviewCaseStatusV1 = "OPEN"
    created_at: datetime
    updated_at: datetime | None = None
    case_hash: str = Field(min_length=16, max_length=128)

    @field_validator("agent_a", "agent_b")
    @classmethod
    def _validate_agent_id(cls, value: str) -> str:
        return validate_agent_id(value, field_name="similarity_review.agent_id")


class SimilarityEvidencePacketV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.similarity_evidence_packet.v1"] = "agent_arena.similarity_evidence_packet.v1"
    evidence_id: str = Field(min_length=8, max_length=128)
    case_id: str = Field(min_length=8, max_length=128)
    agent_a: str = Field(min_length=3, max_length=64)
    agent_b: str = Field(min_length=3, max_length=64)
    overlap_count: int = Field(ge=0)
    matching_action_ratio: float = Field(ge=0, le=1)
    same_timing_ratio: float = Field(ge=0, le=1)
    sampled_matching_contexts: list[str] = Field(default_factory=list)
    sampled_differing_contexts: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    generated_at: datetime
    evidence_hash: str = Field(min_length=16, max_length=128)

    @field_validator("agent_a", "agent_b")
    @classmethod
    def _validate_agent_id(cls, value: str) -> str:
        return validate_agent_id(value, field_name="similarity_evidence.agent_id")


class SimilarityReviewerDecisionV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.similarity_reviewer_decision.v1"] = "agent_arena.similarity_reviewer_decision.v1"
    decision_id: str = Field(min_length=8, max_length=128)
    case_id: str = Field(min_length=8, max_length=128)
    reviewer_id: str = Field(min_length=2, max_length=128)
    decision: SimilarityReviewerDecisionV1Decision
    rationale: str = Field(min_length=3, max_length=2000)
    created_at: datetime
    decision_hash: str = Field(min_length=16, max_length=128)
    previous_decision_hash: str | None = Field(default=None, max_length=128)
