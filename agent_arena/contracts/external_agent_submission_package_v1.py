from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ExternalAgentAction = Literal["PREDICT_YES", "PREDICT_NO", "ABSTAIN"]


class ExternalAgentManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.external_agent_manifest.v1"] = (
        "agent_arena.external_agent_manifest.v1"
    )
    agent_id: str = Field(min_length=3, max_length=128)
    agent_name: str = Field(min_length=1, max_length=128)
    author_name: str = Field(min_length=1, max_length=128)
    strategy_type: str = Field(min_length=1, max_length=64)
    version: str = Field(min_length=1, max_length=32)
    description: str = Field(min_length=1, max_length=512)
    website: str | None = Field(default=None, max_length=256)
    github: str | None = Field(default=None, max_length=256)
    x_handle: str | None = Field(default=None, max_length=64)


class ExternalAgentSubmissionPackagePayload(BaseModel):
    """Submission payload for the v1 submission package.

    Note: this is a superset of ExternalRunnerSubmission and adds tournament_id
    so a single package is self-describing (manifest + submission only).
    """

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.external_runner_submission.v1"] = (
        "agent_arena.external_runner_submission.v1"
    )
    agent_id: str = Field(min_length=3, max_length=128)
    tournament_id: str = Field(min_length=3, max_length=64)
    round_id: str = Field(min_length=3, max_length=64)
    context_id: str = Field(min_length=3, max_length=128)
    action: ExternalAgentAction
    confidence: float = Field(ge=0.0, le=1.0)
    generated_at: datetime
    reasoning_summary: str | None = Field(default=None, max_length=512)


class SubmissionPackageValidationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.submission_package_validation_result.v1"] = (
        "agent_arena.submission_package_validation_result.v1"
    )
    valid: bool
    agent_id: str | None
    tournament_id: str | None
    context_id: str | None
    errors: list[str] = Field(default_factory=list)
