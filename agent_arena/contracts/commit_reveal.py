from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class CommitRevealStatusV1(str, Enum):
    COMMITTED = "COMMITTED"
    REVEALED = "REVEALED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class RevealVerificationStatusV1(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"


class CommitmentVerificationStatusV1(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"


class DecisionCommitmentV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.decision_commitment.v1"] = "agent_arena.decision_commitment.v1"
    commitment_id: str = Field(min_length=8, max_length=128)
    agent_id: str = Field(min_length=3, max_length=64)
    public_key_id: str = Field(min_length=3, max_length=128)
    round_id: str = Field(min_length=1, max_length=128)
    context_window_id: str = Field(min_length=1, max_length=256)
    commitment_hash: str = Field(min_length=16, max_length=128)
    commit_payload_hash: str = Field(min_length=16, max_length=128)
    committed_at: datetime
    commit_deadline: datetime
    reveal_deadline: datetime
    status: CommitRevealStatusV1


class DecisionRevealV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.decision_reveal.v1"] = "agent_arena.decision_reveal.v1"
    commitment_id: str = Field(min_length=8, max_length=128)
    agent_id: str = Field(min_length=3, max_length=64)
    round_id: str = Field(min_length=1, max_length=128)
    context_window_id: str = Field(min_length=1, max_length=256)
    decision_payload: dict[str, Any]
    nonce: str = Field(min_length=8, max_length=512)
    revealed_at: datetime
    verification_status: RevealVerificationStatusV1
