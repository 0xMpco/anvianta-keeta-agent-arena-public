from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ConfidenceLevel = Literal["insufficient_sample", "low", "medium", "high"]
VerifiedExperimentalFlag = Literal["verified_candidate", "experimental"]
LeaderboardClaimLevel = Literal["experimental", "demo", "holdout_eligible", "verified_display_eligible"]


class StatisticalConfidenceV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.statistical_confidence.v1"] = "agent_arena.statistical_confidence.v1"
    sample_size: int = Field(ge=0)
    completed_rounds: int = Field(ge=0)
    win_rate: float | None = Field(default=None, ge=0, le=1)
    average_score: float | None = None
    score_volatility: float | None = Field(default=None, ge=0)
    drawdown_proxy: float | None = Field(default=None, ge=0)
    confidence_band: str = Field(min_length=3, max_length=64)
    confidence_interval_low: float | None = Field(default=None, ge=0, le=1)
    confidence_interval_high: float | None = Field(default=None, ge=0, le=1)
    confidence_method: str = Field(default="conservative_threshold_v1", min_length=3, max_length=128)
    confidence_level: ConfidenceLevel = "insufficient_sample"
    min_rounds_met: bool = False
    insufficient_sample_warning: str | None = None
    verified_vs_experimental_flag: VerifiedExperimentalFlag = "experimental"
