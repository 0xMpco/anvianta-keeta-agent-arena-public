from __future__ import annotations

from dataclasses import dataclass

from agent_arena.contracts.market_context import MarketContextV1


@dataclass(frozen=True)
class DemoDecisionSpec:
    action: str
    target_exposure: float
    confidence: float
    reasoning: str
    feature_refs_used: list[str]


def _s(value: str | None) -> str:
    return (value or "").lower()


def _is_bullish(ctx: MarketContextV1) -> bool:
    stack = _s(ctx.trend_stack_15_60_240)
    return (
        ("up" in stack or "bull" in stack)
        or ("up" in _s(ctx.htf_15_trend_direction))
        or ("bull" in _s(ctx.canonical_trend_label))
        or (ctx.higher_timeframe_alignment_score is not None and ctx.higher_timeframe_alignment_score >= 0.25)
    )


def _is_bearish(ctx: MarketContextV1) -> bool:
    stack = _s(ctx.trend_stack_15_60_240)
    return (
        ("down" in stack or "bear" in stack)
        or ("down" in _s(ctx.htf_15_trend_direction))
        or ("bear" in _s(ctx.canonical_trend_label))
        or (ctx.higher_timeframe_alignment_score is not None and ctx.higher_timeframe_alignment_score <= -0.25)
    )


def _is_high_volatility(ctx: MarketContextV1) -> bool:
    vol_label = _s(ctx.canonical_volatility_label)
    if "high" in vol_label or "extreme" in vol_label:
        return True
    if ctx.volatility_percentile_288 is not None and ctx.volatility_percentile_288 >= 0.75:
        return True
    if ctx.atr_pct_14 is not None and ctx.atr_pct_14 >= 0.018:
        return True
    if ctx.atr_pct_72 is not None and ctx.atr_pct_72 >= 0.018:
        return True
    return False


def _clean_context(ctx: MarketContextV1) -> bool:
    quality = _s(ctx.mtf_context_quality)
    confidence = _s(ctx.canonical_regime_confidence)
    if quality in {"high", "good", "clean"}:
        return True
    if confidence in {"high", "medium"} and not _is_high_volatility(ctx):
        return True
    return False


def no_trade_policy(_: MarketContextV1) -> DemoDecisionSpec:
    return DemoDecisionSpec(
        action="NO_TRADE",
        target_exposure=0.0,
        confidence=0.90,
        reasoning="No-trade benchmark agent preserving capital by abstaining.",
        feature_refs_used=["mtf_context_quality", "canonical_primary_regime"],
    )


def momentum_policy(ctx: MarketContextV1) -> DemoDecisionSpec:
    if _is_bearish(ctx):
        return DemoDecisionSpec(
            action="SHORT",
            target_exposure=-0.20,
            confidence=0.62,
            reasoning="Momentum heuristic: bearish higher-timeframe alignment.",
            feature_refs_used=["trend_stack_15_60_240", "htf_15_trend_direction", "canonical_trend_label"],
        )
    return DemoDecisionSpec(
        action="LONG",
        target_exposure=0.20,
        confidence=0.62,
        reasoning="Momentum heuristic: bullish or neutral trend alignment bias.",
        feature_refs_used=["trend_stack_15_60_240", "htf_15_trend_direction", "canonical_trend_label"],
    )


def contrarian_policy(ctx: MarketContextV1) -> DemoDecisionSpec:
    m = momentum_policy(ctx)
    if m.action == "LONG":
        return DemoDecisionSpec(
            action="SHORT",
            target_exposure=-0.18,
            confidence=0.57,
            reasoning="Contrarian heuristic: fade the simple momentum bias.",
            feature_refs_used=m.feature_refs_used,
        )
    return DemoDecisionSpec(
        action="LONG",
        target_exposure=0.18,
        confidence=0.57,
        reasoning="Contrarian heuristic: fade the simple momentum bias.",
        feature_refs_used=m.feature_refs_used,
    )


def risk_monk_policy(ctx: MarketContextV1) -> DemoDecisionSpec:
    if _is_high_volatility(ctx):
        return DemoDecisionSpec(
            action="NO_TRADE",
            target_exposure=0.0,
            confidence=0.84,
            reasoning="Risk Monk: volatility guard active, preserving capital.",
            feature_refs_used=["volatility_percentile_288", "atr_pct_14", "canonical_volatility_label"],
        )
    if not _clean_context(ctx):
        return DemoDecisionSpec(
            action="NO_TRADE",
            target_exposure=0.0,
            confidence=0.80,
            reasoning="Risk Monk: context quality is not clean enough for entry.",
            feature_refs_used=["mtf_context_quality", "canonical_regime_confidence"],
        )
    if _is_bullish(ctx):
        return DemoDecisionSpec(
            action="LONG",
            target_exposure=0.10,
            confidence=0.59,
            reasoning="Risk Monk: clean bullish alignment permits small risk-controlled long.",
            feature_refs_used=["trend_stack_15_60_240", "higher_timeframe_alignment_score", "mtf_context_quality"],
        )
    if _is_bearish(ctx):
        return DemoDecisionSpec(
            action="SHORT",
            target_exposure=-0.10,
            confidence=0.59,
            reasoning="Risk Monk: clean bearish alignment permits small risk-controlled short.",
            feature_refs_used=["trend_stack_15_60_240", "higher_timeframe_alignment_score", "mtf_context_quality"],
        )
    return DemoDecisionSpec(
        action="NO_TRADE",
        target_exposure=0.0,
        confidence=0.76,
        reasoning="Risk Monk: alignment not decisive, abstaining.",
        feature_refs_used=["trend_stack_15_60_240", "higher_timeframe_alignment_score"],
    )


def trend_rider_policy(ctx: MarketContextV1) -> DemoDecisionSpec:
    if _is_bullish(ctx) and not _is_bearish(ctx):
        return DemoDecisionSpec(
            action="LONG",
            target_exposure=0.24,
            confidence=0.66,
            reasoning="Trend Rider: bullish multi-timeframe alignment, riding trend.",
            feature_refs_used=["trend_stack_15_60_240", "htf_15_trend_direction", "canonical_trend_label"],
        )
    if _is_bearish(ctx) and not _is_bullish(ctx):
        return DemoDecisionSpec(
            action="SHORT",
            target_exposure=-0.24,
            confidence=0.66,
            reasoning="Trend Rider: bearish multi-timeframe alignment, riding trend.",
            feature_refs_used=["trend_stack_15_60_240", "htf_15_trend_direction", "canonical_trend_label"],
        )
    return DemoDecisionSpec(
        action="NO_TRADE",
        target_exposure=0.0,
        confidence=0.64,
        reasoning="Trend Rider: alignment conflict, no clean directional edge.",
        feature_refs_used=["trend_stack_15_60_240", "higher_timeframe_alignment_score"],
    )


def volatility_guard_policy(ctx: MarketContextV1) -> DemoDecisionSpec:
    if _is_high_volatility(ctx):
        return DemoDecisionSpec(
            action="NO_TRADE",
            target_exposure=0.0,
            confidence=0.86,
            reasoning="Volatility Guard: high volatility filter blocks entries.",
            feature_refs_used=["volatility_percentile_288", "atr_pct_14", "canonical_volatility_label"],
        )
    if _is_bearish(ctx):
        return DemoDecisionSpec(
            action="SHORT",
            target_exposure=-0.16,
            confidence=0.61,
            reasoning="Volatility Guard: volatility acceptable, bearish trend-follow short.",
            feature_refs_used=["volatility_percentile_288", "trend_stack_15_60_240", "canonical_trend_label"],
        )
    if _is_bullish(ctx):
        return DemoDecisionSpec(
            action="LONG",
            target_exposure=0.16,
            confidence=0.61,
            reasoning="Volatility Guard: volatility acceptable, bullish trend-follow long.",
            feature_refs_used=["volatility_percentile_288", "trend_stack_15_60_240", "canonical_trend_label"],
        )
    return DemoDecisionSpec(
        action="NO_TRADE",
        target_exposure=0.0,
        confidence=0.70,
        reasoning="Volatility Guard: no directional regime despite acceptable volatility.",
        feature_refs_used=["volatility_percentile_288", "canonical_trend_label"],
    )


def range_fade_policy(ctx: MarketContextV1) -> DemoDecisionSpec:
    range_label = _s(ctx.canonical_range_label)
    breakout_label = _s(ctx.canonical_breakout_label)
    if not any(tok in range_label for tok in ("range", "sideways", "chop", "mean")):
        return DemoDecisionSpec(
            action="NO_TRADE",
            target_exposure=0.0,
            confidence=0.74,
            reasoning="Range Fade: range context weak or absent, abstaining.",
            feature_refs_used=["canonical_range_label", "canonical_breakout_label"],
        )
    if "breakout" in breakout_label:
        return DemoDecisionSpec(
            action="NO_TRADE",
            target_exposure=0.0,
            confidence=0.77,
            reasoning="Range Fade: breakout context conflicts with mean-reversion setup.",
            feature_refs_used=["canonical_range_label", "canonical_breakout_label"],
        )
    dist = ctx.distance_from_ma_72_pct or 0.0
    if dist >= 0.35:
        return DemoDecisionSpec(
            action="SHORT",
            target_exposure=-0.14,
            confidence=0.60,
            reasoning="Range Fade: stretched above range mean proxy, fading with controlled short.",
            feature_refs_used=["canonical_range_label", "distance_from_ma_72_pct", "compression_score"],
        )
    if dist <= -0.35:
        return DemoDecisionSpec(
            action="LONG",
            target_exposure=0.14,
            confidence=0.60,
            reasoning="Range Fade: stretched below range mean proxy, fading with controlled long.",
            feature_refs_used=["canonical_range_label", "distance_from_ma_72_pct", "compression_score"],
        )
    return DemoDecisionSpec(
        action="NO_TRADE",
        target_exposure=0.0,
        confidence=0.72,
        reasoning="Range Fade: in-range but no meaningful stretch from mean proxy.",
        feature_refs_used=["canonical_range_label", "distance_from_ma_72_pct"],
    )


def policy_for_agent(agent_id: str, ctx: MarketContextV1) -> DemoDecisionSpec:
    mapping = {
        "sdk_no_trade_agent": no_trade_policy,
        "sdk_momentum_agent": momentum_policy,
        "sdk_contrarian_agent": contrarian_policy,
        "sdk_risk_monk_agent": risk_monk_policy,
        "sdk_trend_rider_agent": trend_rider_policy,
        "sdk_volatility_guard_agent": volatility_guard_policy,
        "sdk_range_fade_agent": range_fade_policy,
    }
    if agent_id not in mapping:
        raise KeyError(f"Unknown demo agent policy: {agent_id}")
    return mapping[agent_id](ctx)
