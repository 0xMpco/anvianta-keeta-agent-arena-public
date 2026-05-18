from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


ExternalRunnerAction = Literal["PREDICT_YES", "PREDICT_NO", "ABSTAIN"]


# ---------------------------------------------------------------------------
# Context — exported by arena, read by external agents
# ---------------------------------------------------------------------------


class ExternalRunnerContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.external_runner_context.v1"] = (
        "agent_arena.external_runner_context.v1"
    )
    context_id: str = Field(min_length=3, max_length=128)
    tournament_id: str = Field(min_length=3, max_length=64)
    season_id: str = Field(min_length=3, max_length=64)
    round_id: str = Field(min_length=3, max_length=64)
    round_number: int = Field(ge=1)
    market_id: str = Field(min_length=3, max_length=64)
    market_question: str = Field(min_length=3, max_length=256)
    asset: Literal["BTC", "ETH"]
    timeframe: Literal["5M"]
    reference_price_open: float = Field(gt=0)
    decision_deadline: datetime
    allowed_actions: list[ExternalRunnerAction]


# ---------------------------------------------------------------------------
# Submission — written by external agents, imported by arena
# ---------------------------------------------------------------------------


class ExternalRunnerSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.external_runner_submission.v1"] = (
        "agent_arena.external_runner_submission.v1"
    )
    agent_id: str = Field(min_length=3, max_length=128)
    round_id: str = Field(min_length=3, max_length=64)
    context_id: str = Field(min_length=3, max_length=128)
    action: ExternalRunnerAction
    confidence: float = Field(ge=0.0, le=1.0)
    generated_at: datetime
    reasoning_summary: str | None = Field(default=None, max_length=512)


# ---------------------------------------------------------------------------
# Validation result — produced by submission_validator
# ---------------------------------------------------------------------------


class ExternalRunnerValidationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.external_runner_validation_result.v1"] = (
        "agent_arena.external_runner_validation_result.v1"
    )
    submission_file: str
    agent_id: str | None
    round_id: str | None
    context_id: str | None
    valid: bool
    rejection_reason: str | None = None
    validated_at: datetime


# ---------------------------------------------------------------------------
# Import result — produced by runner_importer
# ---------------------------------------------------------------------------


class ExternalRunnerImportResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.external_runner_import_result.v1"] = (
        "agent_arena.external_runner_import_result.v1"
    )
    imported_at: datetime
    total_submissions: int = Field(ge=0)
    valid_count: int = Field(ge=0)
    rejected_count: int = Field(ge=0)
    agent_ids_accepted: list[str]
    agent_ids_rejected: list[str]
    validation_results: list[ExternalRunnerValidationResult]


# ---------------------------------------------------------------------------
# Manifest — describes exported contexts batch
# ---------------------------------------------------------------------------


class ExternalRunnerManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.external_runner_manifest.v1"] = (
        "agent_arena.external_runner_manifest.v1"
    )
    manifest_id: str = Field(min_length=3, max_length=128)
    tournament_id: str = Field(min_length=3, max_length=64)
    season_id: str = Field(min_length=3, max_length=64)
    exported_at: datetime
    context_count: int = Field(ge=0)
    context_ids: list[str]
    context_files: list[str]
    protocol_version: Literal["v1"] = "v1"
    submission_schema: str = "agent_arena.external_runner_submission.v1"
    notes: str = ""


# ---------------------------------------------------------------------------
# Public agent profile — safe for external publication
# ---------------------------------------------------------------------------


class ExternalAgentProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.external_agent_profile.v1"] = (
        "agent_arena.external_agent_profile.v1"
    )
    agent_id: str = Field(min_length=3, max_length=128)
    agent_name: str = Field(min_length=1, max_length=128)
    author_name: str = Field(min_length=1, max_length=128)
    strategy_type: str = Field(min_length=1, max_length=64)
    version: str = Field(min_length=1, max_length=32)
    website: str | None = Field(default=None, max_length=256)
    github: str | None = Field(default=None, max_length=256)
    x_handle: str | None = Field(default=None, max_length=64)
    description: str = Field(min_length=1, max_length=512)
    registered_at: datetime
