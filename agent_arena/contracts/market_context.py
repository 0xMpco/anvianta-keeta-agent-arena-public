from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from agent_arena.validators.context_validator import assert_no_forbidden_context_fields


class DataQualityFlags(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lookahead_guard: bool = True
    latest_completed_htf_only: bool = True
    nearest_prior_external_context_only: bool = True
    missing_fields: list[str] = Field(default_factory=list)
    stale_context_flags: list[str] = Field(default_factory=list)
    source_quality_status: str | None = None
    blocked_field_count: int = 0


class SourceRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_project: Literal["trading_core"] = "trading_core"
    source_path: str
    source_row_index: int = Field(ge=0)
    source_base_ts: datetime
    source_schema_version: str | None = None
    source_dataset_version: str | None = None


class MarketContextV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.market_context.v1"] = "agent_arena.market_context.v1"
    context_id: str = Field(min_length=8)
    symbol: str = Field(min_length=1)
    timeframe: str = Field(min_length=1)
    base_ts: datetime
    base_open: Decimal
    base_high: Decimal
    base_low: Decimal
    base_close: Decimal
    base_volume: Decimal

    htf_15_close: Decimal | None = None
    htf_15_trend_direction: str | None = None
    htf_60_close: Decimal | None = None
    htf_60_trend_direction: str | None = None
    htf_240_close: Decimal | None = None
    htf_240_trend_direction: str | None = None
    htf_D_close: Decimal | None = None
    htf_D_trend_direction: str | None = None
    trend_stack_15_60_240: str | None = None
    higher_timeframe_alignment_score: float | None = Field(default=None, ge=-1.0, le=1.0)
    mtf_context_quality: str | None = None

    canonical_primary_regime: str | None = None
    canonical_trend_label: str | None = None
    canonical_range_label: str | None = None
    canonical_volatility_label: str | None = None
    canonical_breakout_label: str | None = None
    canonical_compression_label: str | None = None
    canonical_regime_confidence: str | None = None
    canonical_regime_reason: str | None = None

    atr_pct_14: float | None = None
    atr_pct_72: float | None = None
    rolling_realized_vol_72: float | None = None
    rolling_realized_vol_288: float | None = None
    volatility_percentile_288: float | None = Field(default=None, ge=0.0, le=1.0)
    volatility_zscore_288: float | None = None
    compression_score: float | None = None
    is_compression_candidate: bool | None = None
    breakout_strength_36: float | None = None
    breakout_strength_72: float | None = None
    distance_from_ma_72_pct: float | None = None
    ma_slope_72: float | None = None
    impulse_score: float | None = None
    pullback_score: float | None = None
    body_ratio: float | None = None
    wick_ratio: float | None = None
    quality_status: str | None = None

    macro_funding_rate: float | None = None
    macro_funding_rate_pct: float | None = None
    macro_funding_age_minutes: float | None = Field(default=None, ge=0.0)
    macro_funding_join_status: str | None = None
    macro_open_interest: float | None = Field(default=None, ge=0.0)
    macro_open_interest_age_minutes: float | None = Field(default=None, ge=0.0)
    macro_open_interest_join_status: str | None = None
    macro_oi_change_5m_pct: float | None = None
    macro_oi_change_1h_pct: float | None = None
    macro_oi_change_4h_pct: float | None = None
    macro_risk_label: str | None = None
    macro_external_context_confidence: str | None = None
    macro_missing_external_fields: list[str] = Field(default_factory=list)
    macro_context_reason: list[str] = Field(default_factory=list)

    data_quality: DataQualityFlags
    source_ref: SourceRef

    @model_validator(mode="before")
    @classmethod
    def reject_forbidden_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            assert_no_forbidden_context_fields(data)
        return data

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def validate_candle(self) -> MarketContextV1:
        if self.base_high < self.base_low:
            raise ValueError("base_high must be >= base_low")
        if not (self.base_low <= self.base_open <= self.base_high):
            raise ValueError("base_open must be within base_low/base_high")
        if not (self.base_low <= self.base_close <= self.base_high):
            raise ValueError("base_close must be within base_low/base_high")
        if self.base_volume < 0:
            raise ValueError("base_volume must be non-negative")
        if not self.data_quality.lookahead_guard:
            raise ValueError("lookahead_guard must be true for Krok 1 contexts")
        return self
