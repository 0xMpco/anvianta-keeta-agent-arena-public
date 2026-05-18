from __future__ import annotations

from agent_arena.kernel.token_utility import build_sample_stakes_preview, build_token_utility_spec


def test_token_utility_builder_policies() -> None:
    spec = build_token_utility_spec()
    assert spec.status == "NOT_LAUNCHED"
    assert "Keeta" in spec.kta_role or "Keeta" in spec.kta_role
    assert "utility" in spec.anvi_role.lower()
    assert "spam" in str(spec.staking_policy).lower()
    assert "stake does not" in str(spec.reputation_policy).lower()


def test_sample_stakes_preview() -> None:
    stakes = build_sample_stakes_preview()
    ids = {row["agent_id"] for row in stakes["records"]}
    assert {
        "sdk_no_trade_agent",
        "sdk_momentum_agent",
        "sdk_contrarian_agent",
        "sdk_risk_monk_agent",
        "sdk_trend_rider_agent",
        "sdk_volatility_guard_agent",
        "sdk_range_fade_agent",
    } <= ids
    assert all(row["stake_status"] == "SIMULATED_ONLY" for row in stakes["records"])
    assert all(row["not_real_token"] is True for row in stakes["records"])
