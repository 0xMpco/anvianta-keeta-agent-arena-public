from __future__ import annotations

import hashlib
import json
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent_arena.contracts.market_context import MarketContextV1


Availability = Literal["available", "derived", "unavailable"]
ConfidenceBand = Literal["unavailable", "low", "moderate", "high"]


class ContextValueV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: float | str | bool | None = None
    status: Availability
    source_field: str | None = None
    note: str | None = None

    @model_validator(mode="after")
    def require_explicit_missing_value(self) -> "ContextValueV1":
        if self.status == "unavailable" and self.value is not None:
            raise ValueError("unavailable context values must use null value")
        return self


class ObservedMarketDataV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str
    timeframe: str
    candle_timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    source_project: str
    source_path: str
    source_row_index: int = Field(ge=0)
    data_quality_status: str | None = None
    missing_fields: list[str] = Field(default_factory=list)


class TechnicalIndicatorsV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rsi14: ContextValueV1
    macd_line: ContextValueV1
    macd_signal: ContextValueV1
    macd_histogram: ContextValueV1
    ema20: ContextValueV1
    ema50: ContextValueV1
    atr14: ContextValueV1
    volume_regime: ContextValueV1
    momentum_bias: ContextValueV1
    volatility_regime: ContextValueV1


class RegimeContextV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary_regime: ContextValueV1
    trend_label: ContextValueV1
    range_label: ContextValueV1
    volatility_label: ContextValueV1
    breakout_label: ContextValueV1
    compression_label: ContextValueV1
    regime_confidence: ContextValueV1


class NoLookaheadBoundaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    latest_visible_candle_timestamp: datetime
    replay_cutoff: datetime
    timestamp_boundary: datetime
    replay_window_id: str
    round_id: str
    forbidden_future_access: bool = True
    context_boundary_hash: str | None = Field(default=None, min_length=8, max_length=128)
    boundary_note: str = (
        "Decision context is bounded to the latest visible candle and metadata available at decision time."
    )

    @model_validator(mode="after")
    def enforce_boundary_order(self) -> "NoLookaheadBoundaryV1":
        if self.latest_visible_candle_timestamp > self.replay_cutoff:
            raise ValueError("latest_visible_candle_timestamp must be <= replay_cutoff")
        if self.timestamp_boundary != self.replay_cutoff:
            raise ValueError("timestamp_boundary must equal replay_cutoff for v1 replay contexts")
        if not self.forbidden_future_access:
            raise ValueError("forbidden_future_access must be true")
        return self


class AgentDecisionContextV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_decision_context.v1"] = "agent_arena.agent_decision_context.v1"
    context_id: str = Field(min_length=8)
    market_context: dict[str, ObservedMarketDataV1]
    technical_indicators: TechnicalIndicatorsV1
    regime: RegimeContextV1
    allowed_actions: list[str] = Field(min_length=1)
    confidence: ContextValueV1
    confidence_band: ConfidenceBand = "unavailable"
    risk_flags: list[str] = Field(default_factory=list)
    no_lookahead_boundary: NoLookaheadBoundaryV1
    operator_metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    reviewer_note: str = (
        "Evidence/transparency context only. It is not a profitability, alpha, production, or execution claim."
    )


def _sha256_json(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), default=str).encode("utf-8")
    return f"sha256:{hashlib.sha256(encoded).hexdigest()}"


def _value(value: Any, *, source_field: str, note: str | None = None) -> ContextValueV1:
    if value is None:
        return ContextValueV1(value=None, status="unavailable", source_field=source_field, note=note or "Not present in source context.")
    return ContextValueV1(value=value, status="available", source_field=source_field, note=note)


def _derived(value: Any, *, source_field: str, note: str) -> ContextValueV1:
    if value is None or str(value).strip().lower() in {"", "unknown", "none", "null"}:
        return ContextValueV1(value=None, status="unavailable", source_field=source_field, note="Source did not contain a usable value.")
    return ContextValueV1(value=str(value).lower(), status="derived", source_field=source_field, note=note)


def _confidence_band(value: float | None) -> ConfidenceBand:
    if value is None:
        return "unavailable"
    if value >= 0.75:
        return "high"
    if value >= 0.5:
        return "moderate"
    return "low"


def _risk_flags(ctx: MarketContextV1, technical: TechnicalIndicatorsV1) -> list[str]:
    flags: list[str] = []
    missing = list(ctx.data_quality.missing_fields)
    if missing:
        flags.append(f"missing_source_fields:{','.join(sorted(missing))}")
    if technical.rsi14.status == "unavailable":
        flags.append("rsi14_unavailable")
    if technical.macd_histogram.status == "unavailable":
        flags.append("macd_unavailable")
    if technical.ema20.status == "unavailable" or technical.ema50.status == "unavailable":
        flags.append("ema20_ema50_unavailable")
    if not ctx.data_quality.lookahead_guard:
        flags.append("lookahead_guard_not_confirmed")
    if ctx.quality_status:
        flags.append(f"source_quality:{ctx.quality_status}")
    if not flags:
        flags.append("no_context_risk_flags_reported")
    return flags


def build_agent_decision_context(
    ctx: MarketContextV1,
    *,
    round_id: str,
    replay_window_id: str,
    allowed_actions: list[str],
    confidence: float | None = None,
    operator_metadata: dict[str, str | int | float | bool | None] | None = None,
) -> AgentDecisionContextV1:
    observed = ObservedMarketDataV1(
        symbol=ctx.symbol,
        timeframe=ctx.timeframe,
        candle_timestamp=ctx.base_ts,
        open=ctx.base_open,
        high=ctx.base_high,
        low=ctx.base_low,
        close=ctx.base_close,
        volume=ctx.base_volume,
        source_project=ctx.source_ref.source_project,
        source_path=ctx.source_ref.source_path,
        source_row_index=ctx.source_ref.source_row_index,
        data_quality_status=ctx.data_quality.source_quality_status or ctx.quality_status,
        missing_fields=list(ctx.data_quality.missing_fields),
    )
    technical = TechnicalIndicatorsV1(
        rsi14=_value(None, source_field="rsi14", note="RSI14 was not present in MarketContextV1 source rows."),
        macd_line=_value(None, source_field="macd_line", note="MACD line was not present in MarketContextV1 source rows."),
        macd_signal=_value(None, source_field="macd_signal", note="MACD signal was not present in MarketContextV1 source rows."),
        macd_histogram=_value(None, source_field="macd_histogram", note="MACD histogram was not present in MarketContextV1 source rows."),
        ema20=_value(None, source_field="ema20", note="EMA20 was not present in MarketContextV1 source rows."),
        ema50=_value(None, source_field="ema50", note="EMA50 was not present in MarketContextV1 source rows."),
        atr14=_value(ctx.atr_pct_14, source_field="atr_pct_14", note="ATR14 is exposed as source ATR percentage when available."),
        volume_regime=_value(None, source_field="volume_regime", note="No rolling volume baseline was available in this source context."),
        momentum_bias=_derived(
            ctx.htf_15_trend_direction,
            source_field="htf_15_trend_direction",
            note="Derived from latest visible lower-timeframe trend direction only.",
        ),
        volatility_regime=_derived(
            ctx.canonical_volatility_label,
            source_field="canonical_volatility_label",
            note="Derived from canonical regime label available in the source context.",
        ),
    )
    regime = RegimeContextV1(
        primary_regime=_derived(ctx.canonical_primary_regime, source_field="canonical_primary_regime", note="Source canonical regime label."),
        trend_label=_derived(ctx.canonical_trend_label, source_field="canonical_trend_label", note="Source canonical trend label."),
        range_label=_derived(ctx.canonical_range_label, source_field="canonical_range_label", note="Source canonical range label."),
        volatility_label=_derived(ctx.canonical_volatility_label, source_field="canonical_volatility_label", note="Source canonical volatility label."),
        breakout_label=_derived(ctx.canonical_breakout_label, source_field="canonical_breakout_label", note="Source canonical breakout label."),
        compression_label=_derived(ctx.canonical_compression_label, source_field="canonical_compression_label", note="Source canonical compression label."),
        regime_confidence=_derived(ctx.canonical_regime_confidence, source_field="canonical_regime_confidence", note="Source canonical regime confidence label."),
    )
    boundary_payload = {
        "context_id": ctx.context_id,
        "source_row_index": ctx.source_ref.source_row_index,
        "source_base_ts": ctx.source_ref.source_base_ts.isoformat(),
        "latest_visible_candle_timestamp": ctx.base_ts.isoformat(),
        "replay_cutoff": ctx.base_ts.isoformat(),
        "round_id": round_id,
        "replay_window_id": replay_window_id,
        "allowed_actions": allowed_actions,
    }
    return AgentDecisionContextV1(
        context_id=ctx.context_id,
        market_context={"observed_data": observed},
        technical_indicators=technical,
        regime=regime,
        allowed_actions=allowed_actions,
        confidence=_value(confidence, source_field="decision.confidence" if confidence is not None else "confidence"),
        confidence_band=_confidence_band(confidence),
        risk_flags=_risk_flags(ctx, technical),
        no_lookahead_boundary=NoLookaheadBoundaryV1(
            latest_visible_candle_timestamp=ctx.base_ts,
            replay_cutoff=ctx.base_ts,
            timestamp_boundary=ctx.base_ts,
            replay_window_id=replay_window_id,
            round_id=round_id,
            context_boundary_hash=_sha256_json(boundary_payload),
        ),
        operator_metadata={
            "operator_layer": "agent_decision_context",
            "context_schema": "agent_arena.agent_decision_context.v1",
            "source_context_schema": ctx.schema_version,
            **(operator_metadata or {}),
        },
    )
