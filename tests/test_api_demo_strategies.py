from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_demo_strategies_endpoint() -> None:
    client = TestClient(app)
    resp = client.get("/agents/demo-strategies")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["status"] == "OK"
    assert payload["count"] >= 7
    rows = payload["strategies"]
    assert all("agent_id" in row for row in rows)
    assert all("strategy_label" in row for row in rows)
    ids = {row["agent_id"] for row in rows}
    assert {
        "sdk_no_trade_agent",
        "sdk_momentum_agent",
        "sdk_contrarian_agent",
        "sdk_risk_monk_agent",
        "sdk_trend_rider_agent",
        "sdk_volatility_guard_agent",
        "sdk_range_fade_agent",
    } <= ids
