from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class DatasetSplitType(str, Enum):
    TRAINING = "TRAINING"
    PUBLIC_REPLAY = "PUBLIC_REPLAY"
    HOLDOUT = "HOLDOUT"
    DELAYED_OUTCOME = "DELAYED_OUTCOME"


class HoldoutWindowV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    split_id: str = Field(min_length=3, max_length=128)
    split_type: DatasetSplitType
    market_id: str = Field(min_length=2, max_length=128)
    timeframe: str = Field(min_length=1, max_length=64)
    start_ts: datetime
    end_ts: datetime
    outcome_release_status: str = Field(min_length=3, max_length=64)
    outcome_release_at: datetime | None = None
    source_hash: str = Field(min_length=8, max_length=256)


class HoldoutDatasetManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = "agent_arena.holdout_dataset_manifest.v1"
    manifest_id: str = Field(min_length=3, max_length=128)
    generated_at: datetime
    windows: list[HoldoutWindowV1] = Field(default_factory=list)
    manifest_hash: str = Field(min_length=8, max_length=256)
    limitations: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class HoldoutEvaluationEligibilityV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = "agent_arena.holdout_evaluation_eligibility.v1"
    agent_id: str = Field(min_length=3, max_length=128)
    eligible_for_verified: bool
    status: str = Field(min_length=3, max_length=64)
    reasons: list[str] = Field(default_factory=list)
    checked_windows: int = Field(ge=0)
    checked_at: datetime
