from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from agent_arena.contracts.market_context import DataQualityFlags, MarketContextV1, SourceRef
from agent_arena.validators.context_validator import assert_no_forbidden_context_fields


APPROVED_CONTEXT_FIELDS = [
    "schema_version",
    "context_id",
    "symbol",
    "timeframe",
    "base_ts",
    "base_open",
    "base_high",
    "base_low",
    "base_close",
    "base_volume",
    "htf_15_close",
    "htf_15_trend_direction",
    "htf_60_close",
    "htf_60_trend_direction",
    "htf_240_close",
    "htf_240_trend_direction",
    "htf_D_close",
    "htf_D_trend_direction",
    "trend_stack_15_60_240",
    "higher_timeframe_alignment_score",
    "mtf_context_quality",
    "canonical_primary_regime",
    "canonical_trend_label",
    "canonical_range_label",
    "canonical_volatility_label",
    "canonical_breakout_label",
    "canonical_compression_label",
    "canonical_regime_confidence",
    "canonical_regime_reason",
    "atr_pct_14",
    "atr_pct_72",
    "rolling_realized_vol_72",
    "rolling_realized_vol_288",
    "volatility_percentile_288",
    "volatility_zscore_288",
    "compression_score",
    "is_compression_candidate",
    "breakout_strength_36",
    "breakout_strength_72",
    "distance_from_ma_72_pct",
    "ma_slope_72",
    "impulse_score",
    "pullback_score",
    "body_ratio",
    "wick_ratio",
    "quality_status",
    "macro_funding_rate",
    "macro_funding_rate_pct",
    "macro_funding_age_minutes",
    "macro_funding_join_status",
    "macro_open_interest",
    "macro_open_interest_age_minutes",
    "macro_open_interest_join_status",
    "macro_oi_change_5m_pct",
    "macro_oi_change_1h_pct",
    "macro_oi_change_4h_pct",
    "macro_risk_label",
    "macro_external_context_confidence",
    "macro_missing_external_fields",
    "macro_context_reason",
    "data_quality",
    "source_ref",
]


def _context_id(row: dict[str, Any], source_row_index: int) -> str:
    material = {
        "symbol": row.get("symbol"),
        "timeframe": row.get("timeframe") or row.get("base_timeframe"),
        "base_ts": row.get("base_ts"),
        "source_row_index": source_row_index,
        "schema": "agent_arena.market_context.v1",
    }
    digest = hashlib.sha256(json.dumps(material, sort_keys=True).encode("utf-8")).hexdigest()
    return f"ctx_{digest[:24]}"


def _as_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    if value in (None, ""):
        return []
    return [str(value)]


def project_trading_core_row(row: dict[str, Any], *, source_path: Path, source_row_index: int) -> MarketContextV1:
    projected: dict[str, Any] = {
        "schema_version": "agent_arena.market_context.v1",
        "context_id": _context_id(row, source_row_index),
        "symbol": row.get("symbol"),
        "timeframe": row.get("timeframe") or row.get("base_timeframe"),
        "base_ts": row.get("base_ts"),
        "base_open": row.get("base_open"),
        "base_high": row.get("base_high"),
        "base_low": row.get("base_low"),
        "base_close": row.get("base_close"),
        "base_volume": row.get("base_volume"),
        "htf_15_close": row.get("htf_15_close"),
        "htf_15_trend_direction": row.get("htf_15_trend_direction"),
        "htf_60_close": row.get("htf_60_close"),
        "htf_60_trend_direction": row.get("htf_60_trend_direction"),
        "htf_240_close": row.get("htf_240_close"),
        "htf_240_trend_direction": row.get("htf_240_trend_direction"),
        "htf_D_close": row.get("htf_D_close"),
        "htf_D_trend_direction": row.get("htf_D_trend_direction"),
        "trend_stack_15_60_240": row.get("trend_stack_15_60_240"),
        "higher_timeframe_alignment_score": row.get("higher_timeframe_alignment_score"),
        "mtf_context_quality": row.get("mtf_context_quality"),
        "canonical_primary_regime": row.get("canonical_primary_regime"),
        "canonical_trend_label": row.get("canonical_trend_label"),
        "canonical_range_label": row.get("canonical_range_label"),
        "canonical_volatility_label": row.get("canonical_volatility_label"),
        "canonical_breakout_label": row.get("canonical_breakout_label"),
        "canonical_compression_label": row.get("canonical_compression_label"),
        "canonical_regime_confidence": row.get("canonical_regime_confidence"),
        "canonical_regime_reason": row.get("canonical_regime_reason"),
        "atr_pct_14": row.get("atr_pct_14"),
        "atr_pct_72": row.get("atr_pct_72"),
        "rolling_realized_vol_72": row.get("rolling_realized_vol_72"),
        "rolling_realized_vol_288": row.get("rolling_realized_vol_288"),
        "volatility_percentile_288": row.get("volatility_percentile_288"),
        "volatility_zscore_288": row.get("volatility_zscore_288"),
        "compression_score": row.get("compression_score"),
        "is_compression_candidate": row.get("is_compression_candidate"),
        "breakout_strength_36": row.get("breakout_strength_36"),
        "breakout_strength_72": row.get("breakout_strength_72"),
        "distance_from_ma_72_pct": row.get("distance_from_ma_72_pct"),
        "ma_slope_72": row.get("ma_slope_72"),
        "impulse_score": row.get("impulse_score"),
        "pullback_score": row.get("pullback_score"),
        "body_ratio": row.get("body_ratio"),
        "wick_ratio": row.get("wick_ratio"),
        "quality_status": row.get("quality_status"),
        "macro_funding_rate": row.get("macro_funding_rate"),
        "macro_funding_rate_pct": row.get("macro_funding_rate_pct"),
        "macro_funding_age_minutes": row.get("macro_funding_age_minutes"),
        "macro_funding_join_status": row.get("macro_funding_join_status"),
        "macro_open_interest": row.get("macro_open_interest"),
        "macro_open_interest_age_minutes": row.get("macro_open_interest_age_minutes"),
        "macro_open_interest_join_status": row.get("macro_open_interest_join_status"),
        "macro_oi_change_5m_pct": row.get("macro_oi_change_5m_pct"),
        "macro_oi_change_1h_pct": row.get("macro_oi_change_1h_pct"),
        "macro_oi_change_4h_pct": row.get("macro_oi_change_4h_pct"),
        "macro_risk_label": row.get("macro_risk_label"),
        "macro_external_context_confidence": row.get("macro_external_context_confidence"),
        "macro_missing_external_fields": _as_list(row.get("macro_missing_external_fields")),
        "macro_context_reason": _as_list(row.get("macro_context_reason")),
        "data_quality": DataQualityFlags(
            lookahead_guard=True,
            latest_completed_htf_only=True,
            nearest_prior_external_context_only=True,
            missing_fields=_as_list(row.get("missing_features")),
            stale_context_flags=[
                field
                for field in ("macro_funding_join_status", "macro_open_interest_join_status")
                if row.get(field) and str(row.get(field)).upper() == "STALE"
            ],
            source_quality_status=row.get("quality_status"),
            blocked_field_count=0,
        ),
        "source_ref": SourceRef(
            source_path=str(source_path),
            source_row_index=source_row_index,
            source_base_ts=row.get("base_ts"),
            source_schema_version=row.get("canonical_schema_version"),
            source_dataset_version=row.get("canonical_dataset_version"),
        ),
    }
    projected = {key: value for key, value in projected.items() if key in APPROVED_CONTEXT_FIELDS}
    assert_no_forbidden_context_fields(projected)
    return MarketContextV1.model_validate(projected)
