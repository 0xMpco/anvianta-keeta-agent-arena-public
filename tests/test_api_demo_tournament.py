"""Tests for demo tournament API — Krok 108 / 109 / 119 / 120 / 123 / 124 / 125 / 126."""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from agent_arena.api.app import app
from agent_arena.api.demo_tournament_routes import (
    DEMO_AGENT_IDS,
    DEMO_AGENT_PROFILES,
    DEMO_AGENT_REQUEST_PATH,
    reset_demo_tournament_store,
)


@pytest.fixture(autouse=True)
def _reset_store():
    reset_demo_tournament_store()
    yield
    reset_demo_tournament_store()


client = TestClient(app)


# ── Health / status ───────────────────────────────────────────────────────────

def test_health_includes_demo_mode():
    resp = client.get("/health")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["status"] == "ok"
    assert "demo_mode" in payload
    assert "env" in payload


def test_arena_status_ok():
    resp = client.get("/arena/status")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["status"] == "ok"
    assert payload["demo_mode"] is True
    assert payload["safety"]["no_live_trading"] is True
    assert payload["safety"]["paper_only"] is True
    assert "updated_at" in payload


# ── External agent register ───────────────────────────────────────────────────

def test_register_external_agent():
    resp = client.post("/external/agents/register", json={
        "agent_id": "openclaw_demo_agent",
        "display_name": "OpenClaw Demo Agent",
        "agent_type": "external_llm_agent",
        "description": "OpenClaw-connected demo agent",
    })
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["status"] == "registered"
    assert payload["agent_id"] == "openclaw_demo_agent"
    assert payload["demo_mode"] is True
    assert "registered_at" in payload
    assert "tournament_id" in payload


def test_register_external_agent_idempotent():
    body = {
        "agent_id": "openclaw_demo_agent",
        "display_name": "OpenClaw Demo Agent",
        "agent_type": "external_llm_agent",
    }
    r1 = client.post("/external/agents/register", json=body)
    r2 = client.post("/external/agents/register", json=body)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r2.json()["status"] == "already_registered"


def test_register_missing_fields_rejected():
    resp = client.post("/external/agents/register", json={})
    assert resp.status_code == 422


# ── External decisions ────────────────────────────────────────────────────────

def _register():
    client.post("/external/agents/register", json={
        "agent_id": "openclaw_demo_agent",
        "display_name": "OpenClaw Demo Agent",
    })


def test_submit_decision_accepted():
    _register()
    resp = client.post("/external/decisions", json={
        "agent_id": "openclaw_demo_agent",
        "round_id": "current_or_demo_round",
        "market_id": "btc_5m_demo",
        "action": "BUY_YES",
        "confidence": 0.75,
        "reasoning": "Momentum is strong upward.",
        "metadata": {"source": "openclaw", "model": "gpt-5.5"},
    })
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["accepted"] is True
    assert payload["agent_id"] == "openclaw_demo_agent"
    assert payload["action"] == "BUY_YES"
    assert "decision_id" in payload
    assert payload["local_hash"].startswith("sha256:")
    assert payload["demo_mode"] is True


def test_submit_decision_hold():
    _register()
    resp = client.post("/external/decisions", json={
        "agent_id": "openclaw_demo_agent",
        "action": "HOLD",
        "confidence": 0.5,
    })
    assert resp.status_code == 200
    assert resp.json()["accepted"] is True
    assert resp.json()["action"] == "HOLD"


def test_submit_decision_invalid_action_rejected():
    _register()
    resp = client.post("/external/decisions", json={
        "agent_id": "openclaw_demo_agent",
        "action": "MARKET_BUY",
        "confidence": 0.9,
    })
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["accepted"] is False
    assert "rejection_reason" in payload


def test_submit_decision_unregistered_agent_rejected():
    resp = client.post("/external/decisions", json={
        "agent_id": "ghost_agent_xyz",
        "action": "BUY_YES",
        "confidence": 0.9,
    })
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["accepted"] is False
    assert "not registered" in payload["rejection_reason"]


# ── Tournament tick ───────────────────────────────────────────────────────────

def test_tick_no_decisions():
    resp = client.post("/arena/demo-tournament/tick")
    assert resp.status_code == 200
    assert resp.json()["status"] == "no_decisions"


def test_full_flow_register_submit_tick():
    _register()
    # Submit two decisions
    client.post("/external/decisions", json={
        "agent_id": "openclaw_demo_agent",
        "action": "BUY_YES",
        "confidence": 0.8,
    })
    # Tick 1
    resp = client.post("/arena/demo-tournament/tick")
    assert resp.status_code == 200
    tick = resp.json()
    assert tick["status"] == "ok"
    assert tick["tick"] == 1
    assert tick["decisions_evaluated"] == 1
    assert len(tick["leaderboard"]) == 1
    assert tick["leaderboard"][0]["agent_id"] == "openclaw_demo_agent"


def test_score_accumulates_across_ticks():
    _register()
    for _ in range(3):
        client.post("/external/decisions", json={
            "agent_id": "openclaw_demo_agent",
            "action": "BUY_YES",
            "confidence": 0.8,
        })
        client.post("/arena/demo-tournament/tick")

    state_resp = client.get("/arena/demo-tournament/state")
    assert state_resp.status_code == 200
    state = state_resp.json()
    agent_score = state["scores"]["openclaw_demo_agent"]
    assert agent_score != 0  # score must have changed across 3 rounds


def test_tournament_state_includes_required_fields():
    _register()
    resp = client.get("/arena/demo-tournament/state")
    assert resp.status_code == 200
    state = resp.json()
    for key in ["tournament_id", "demo_mode", "active_round_id", "tick_count",
                "agents", "markets", "leaderboard", "local_hash", "updated_at"]:
        assert key in state, f"missing key: {key}"
    assert state["demo_mode"] is True
    assert state["local_hash"].startswith("sha256:")


def test_multiple_agents_ranked():
    # Register two agents
    client.post("/external/agents/register", json={"agent_id": "agent_alpha", "display_name": "Alpha"})
    client.post("/external/agents/register", json={"agent_id": "agent_beta",  "display_name": "Beta"})

    # Alpha submits BUY_YES, beta submits BUY_NO
    client.post("/external/decisions", json={"agent_id": "agent_alpha", "action": "BUY_YES", "confidence": 0.9})
    client.post("/external/decisions", json={"agent_id": "agent_beta",  "action": "BUY_NO",  "confidence": 0.9})

    # Tick 1 — fixture[0] is UP, so BUY_YES wins, BUY_NO loses
    tick = client.post("/arena/demo-tournament/tick").json()
    lb = tick["leaderboard"]
    assert lb[0]["agent_id"] == "agent_alpha"
    assert lb[0]["cumulative_score"] > lb[1]["cumulative_score"]


def test_reset_clears_state():
    _register()
    client.post("/external/decisions", json={"agent_id": "openclaw_demo_agent", "action": "HOLD"})
    client.post("/arena/demo-tournament/tick")
    resp = client.delete("/arena/demo-tournament/reset")
    assert resp.status_code == 200
    state = client.get("/arena/demo-tournament/state").json()
    assert state["tick_count"] == 0
    assert state["agents"] == {}


def test_arena_activity_feed_captures_live_events():
    client.post("/external/agents/register", json={"agent_id": "openclaw_demo_agent", "display_name": "OpenClaw"})
    client.get("/external/round-context")
    client.post("/external/decisions", json={
        "agent_id": "openclaw_demo_agent",
        "action": "BUY_YES",
        "confidence": 0.72,
        "metadata": {"source": "openclaw", "profile": "openclaw"},
    })
    client.post("/arena/demo-tournament/tick")
    activity = client.get("/arena/activity")
    assert activity.status_code == 200
    payload = activity.json()
    assert payload["demo_mode"] is True
    assert payload["source"] == "demo_tournament_runtime"
    events = payload["events"]
    assert len(events) >= 4
    event_types = {row["type"] for row in events}
    assert "agent_registered" in event_types
    assert "context_requested" in event_types
    assert "decision_submitted" in event_types
    assert "round_evaluated" in event_types
    assert "leaderboard_updated" in event_types
    submitted = next((row for row in events if row["type"] == "decision_submitted"), None)
    assert submitted is not None
    assert submitted["details"]["source"] == "openclaw"
    assert submitted["details"]["profile"] == "openclaw"
    assert submitted["details"]["metadata"]["source"] == "openclaw"


# ── Round context (Krok 119) ──────────────────────────────────────────────────

def test_round_context_returns_required_fields():
    resp = client.get("/external/round-context")
    assert resp.status_code == 200
    ctx = resp.json()
    for key in [
        "tournament_id", "round_id", "market_id", "market_type",
        "prompt", "allowed_actions", "deadline_utc", "demo_fixture_hint",
        "scoring_summary", "risk_limits", "required_response_schema",
        "current_leaderboard_snapshot", "market_data_summary",
        "live_data_available", "agent_signal_context", "intelligence_context_summary",
        "agent_decision_context", "local_hash", "proof_hash",
        "response_endpoint", "demo_mode",
    ]:
        assert key in ctx, f"missing key: {key}"
    assert ctx["local_hash"].startswith("sha256:")
    assert ctx["proof_hash"] == ctx["local_hash"]
    assert ctx["demo_mode"] is True
    assert isinstance(ctx["allowed_actions"], list)
    assert "BUY_YES" in ctx["allowed_actions"]
    assert "symbols" in ctx["market_data_summary"]
    assert "market_regime" in ctx["market_data_summary"]
    decision_context = ctx["agent_decision_context"]
    assert decision_context["schema_version"] == "agent_arena.agent_decision_context.v1"
    assert decision_context["technical_indicators"]["rsi14"]["status"] == "unavailable"
    assert decision_context["no_lookahead_boundary"]["forbidden_future_access"] is True
    assert decision_context["allowed_actions"] == ctx["allowed_actions"]


def test_market_context_endpoint_returns_stable_schema():
    resp = client.get("/data/market-context")
    assert resp.status_code == 200
    payload = resp.json()
    for key in [
        "timestamp",
        "symbols",
        "volatility_proxy",
        "trend_momentum_summary",
        "market_regime",
        "data_freshness",
        "source_labels",
        "fallback_demo",
        "live_provider_error",
    ]:
        assert key in payload, f"missing key: {key}"
    assert "BTC" in payload["symbols"]
    assert "ETH" in payload["symbols"]
    assert isinstance(payload["fallback_demo"], bool)
    assert "primary" in payload["source_labels"]


def test_intelligence_context_endpoint_for_btc_and_eth():
    btc = client.get("/data/intelligence-context?symbol=BTC&timeframe=24H")
    eth = client.get("/data/intelligence-context?symbol=ETH&timeframe=4H")
    assert btc.status_code == 200
    assert eth.status_code == 200
    b = btc.json()
    e = eth.json()
    assert b["symbol"] == "BTC"
    assert e["symbol"] == "ETH"
    assert b["agent_context"]["market"] == "BTC/USD"
    assert e["agent_context"]["market"] == "ETH/USD"
    assert b["agent_context"]["timeframe"] == "24H"
    assert e["agent_context"]["timeframe"] == "4H"
    assert b["chart"]["points"]
    assert e["chart"]["points"]
    assert "candles" in b
    assert "price_source" in b
    assert b["price_consistency_status"] in {"ok", "mismatch_corrected", "fallback"}
    assert "chart_last_close" in b
    assert b["agent_context"]["price"] == b["price"]
    assert b["quant_signals"]["spot_price"] == b["price"]
    assert "technical_indicators" in b
    assert "agent_signal_summary" in b
    assert "timeframe_intelligence" in b
    assert "cross_timeframe_alignment" in b
    assert "market_regime_v2" in b
    assert "market_regime_v2_reason" in b


def test_intelligence_context_unsupported_symbol_returns_400():
    resp = client.get("/data/intelligence-context?symbol=SOL")
    assert resp.status_code == 400
    body = resp.json()
    assert "unsupported symbol" in body["detail"]


def test_intelligence_chart_endpoint_shape():
    resp = client.get("/data/intelligence-chart?symbol=BTC&timeframe=24H")
    assert resp.status_code == 200
    payload = resp.json()
    for key in ["symbol", "pair", "timeframe", "source", "candles", "line", "live_candles", "chart_demo", "freshness"]:
        assert key in payload
    assert payload["symbol"] == "BTC"
    assert payload["timeframe"] == "24H"
    assert len(payload["candles"]) > 0
    assert len(payload["line"]) > 0


def test_intelligence_chart_unsupported_timeframe_returns_400():
    resp = client.get("/data/intelligence-chart?symbol=BTC&timeframe=2H")
    assert resp.status_code == 400
    assert "unsupported timeframe" in resp.json()["detail"]


def test_round_context_empty_state_no_agents():
    resp = client.get("/external/round-context")
    assert resp.status_code == 200
    ctx = resp.json()
    assert ctx["current_leaderboard_snapshot"] == []
    assert "round_id" in ctx["required_response_schema"]


def test_round_context_includes_registered_agents():
    _register()
    resp = client.get("/external/round-context")
    lb = resp.json()["current_leaderboard_snapshot"]
    assert any(r["agent_id"] == "openclaw_demo_agent" for r in lb)


def test_round_context_hash_stable_same_round():
    r1 = client.get("/external/round-context").json()
    r2 = client.get("/external/round-context").json()
    assert r1["local_hash"] == r2["local_hash"]
    assert r1["round_id"] == r2["round_id"]


def test_round_context_round_advances_after_tick():
    _register()
    ctx_before = client.get("/external/round-context").json()
    client.post("/external/decisions", json={"agent_id": "openclaw_demo_agent", "action": "BUY_YES"})
    client.post("/arena/demo-tournament/tick")
    ctx_after = client.get("/external/round-context").json()
    assert ctx_after["round_id"] != ctx_before["round_id"]
    assert ctx_after["local_hash"] != ctx_before["local_hash"]


def test_round_context_prompt_contains_key_phrases():
    resp = client.get("/external/round-context")
    prompt = resp.json()["prompt"]
    assert "demo_tournament_v1" in prompt
    assert "BUY_YES" in prompt
    assert "No real funds" in prompt


# ── Agent decision request artifact (Krok 120) ───────────────────────────────

def test_artifact_written_on_round_context_call():
    if DEMO_AGENT_REQUEST_PATH.exists():
        DEMO_AGENT_REQUEST_PATH.unlink()
    client.get("/external/round-context")
    assert DEMO_AGENT_REQUEST_PATH.exists()
    artifact = json.loads(DEMO_AGENT_REQUEST_PATH.read_text())
    assert artifact["demo_mode"] is True
    assert artifact["local_hash"].startswith("sha256:")
    assert "round_context" in artifact
    assert "request_id" in artifact
    assert artifact["response_endpoint"] == "/external/decisions"
    assert artifact["target_agent_type"] == "external_llm_agent"


def test_artifact_request_id_stable_same_round():
    client.get("/external/round-context")
    a1 = json.loads(DEMO_AGENT_REQUEST_PATH.read_text())
    client.get("/external/round-context")
    a2 = json.loads(DEMO_AGENT_REQUEST_PATH.read_text())
    assert a1["request_id"] == a2["request_id"]


def test_artifact_updated_after_tick():
    _register()
    client.get("/external/round-context")
    a1 = json.loads(DEMO_AGENT_REQUEST_PATH.read_text())
    client.post("/external/decisions", json={"agent_id": "openclaw_demo_agent", "action": "HOLD"})
    client.post("/arena/demo-tournament/tick")
    a2 = json.loads(DEMO_AGENT_REQUEST_PATH.read_text())
    assert a1["request_id"] != a2["request_id"]
    assert a1["round_context"]["round_id"] != a2["round_context"]["round_id"]


def test_reset_removes_artifact():
    client.get("/external/round-context")
    assert DEMO_AGENT_REQUEST_PATH.exists()
    client.delete("/arena/demo-tournament/reset")
    assert not DEMO_AGENT_REQUEST_PATH.exists()


# ── Krok 123: Seed demo agents ────────────────────────────────────────────────

def test_seed_demo_agents_creates_all_four():
    resp = client.post("/arena/demo-tournament/seed-agents")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert set(body["seeded"]) == DEMO_AGENT_IDS
    assert body["skipped"] == []
    assert body["total_agents"] == 4
    assert body["demo_mode"] is True


def test_seed_demo_agents_idempotent():
    client.post("/arena/demo-tournament/seed-agents")
    resp = client.post("/arena/demo-tournament/seed-agents")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body["skipped"]) == DEMO_AGENT_IDS
    assert body["seeded"] == []


def test_seed_does_not_overwrite_external_agent():
    # Register an agent with the same ID as a demo agent via the external endpoint first
    # (should not happen in practice, but let's ensure seed skips it)
    client.post("/external/agents/register", json={
        "agent_id": "momentum_demo_agent",
        "display_name": "External Momentum",
        "agent_type": "external_llm_agent",
    })
    resp = client.post("/arena/demo-tournament/seed-agents")
    body = resp.json()
    assert "momentum_demo_agent" in body["skipped"]
    assert "momentum_demo_agent" not in body["seeded"]


def test_seeded_agents_visible_in_state():
    client.post("/arena/demo-tournament/seed-agents")
    state = client.get("/arena/demo-tournament/state").json()
    for aid in DEMO_AGENT_IDS:
        assert aid in state["agents"]
        agent = state["agents"][aid]
        assert agent["strategy_profile"] != ""
        assert agent["risk_style"] != ""
        assert agent["agent_type"] == "demo_builtin"


def test_seeded_agents_have_all_profile_fields():
    client.post("/arena/demo-tournament/seed-agents")
    state = client.get("/arena/demo-tournament/state").json()
    for profile in DEMO_AGENT_PROFILES:
        aid = profile["agent_id"]
        assert aid in state["agents"]
        row = state["agents"][aid]
        assert row["strategy_profile"] == profile["strategy_profile"]
        assert row["risk_style"] == profile["risk_style"]
        assert row["display_name"] == profile["display_name"]


# ── Krok 124: Auto-decide for demo agents ────────────────────────────────────

def test_auto_decide_creates_decisions_for_demo_agents():
    client.post("/arena/demo-tournament/seed-agents")
    resp = client.post("/arena/demo-tournament/auto-decide")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert len(body["created_decisions"]) == 4
    created_ids = {d["agent_id"] for d in body["created_decisions"]}
    assert created_ids == DEMO_AGENT_IDS
    assert body["demo_mode"] is True
    assert body["local_hash"].startswith("sha256:")


def test_auto_decide_does_not_duplicate_decisions():
    client.post("/arena/demo-tournament/seed-agents")
    r1 = client.post("/arena/demo-tournament/auto-decide").json()
    r2 = client.post("/arena/demo-tournament/auto-decide").json()
    # Second call skips all — already decided
    assert len(r2["created_decisions"]) == 0
    assert set(r2["skipped_agents"]) == DEMO_AGENT_IDS


def test_auto_decide_does_not_touch_external_agents():
    client.post("/external/agents/register", json={
        "agent_id": "openclaw_demo_agent",
        "display_name": "OpenClaw",
    })
    client.post("/arena/demo-tournament/seed-agents")
    resp = client.post("/arena/demo-tournament/auto-decide").json()
    # openclaw is external — must be in skipped, not created
    skipped = resp["skipped_agents"]
    created_ids = {d["agent_id"] for d in resp["created_decisions"]}
    assert "openclaw_demo_agent" in skipped
    assert "openclaw_demo_agent" not in created_ids


def test_auto_decide_momentum_follows_hint():
    client.post("/external/agents/register", json={
        "agent_id": "momentum_demo_agent",
        "display_name": "Momentum Demo",
        "agent_type": "demo_builtin",
        "description": "test",
    })
    # Fixture[0] is UP 0.80 — momentum should BUY_YES
    resp = client.post("/arena/demo-tournament/auto-decide").json()
    created = {d["agent_id"]: d for d in resp["created_decisions"]}
    assert created["momentum_demo_agent"]["action"] == "BUY_YES"


def test_auto_decide_contrarian_opposes_hint():
    client.post("/external/agents/register", json={
        "agent_id": "contrarian_demo_agent",
        "display_name": "Contrarian",
        "agent_type": "demo_builtin",
        "description": "test",
    })
    # Fixture[0] is UP 0.80 — contrarian should BUY_NO
    resp = client.post("/arena/demo-tournament/auto-decide").json()
    created = {d["agent_id"]: d for d in resp["created_decisions"]}
    assert created["contrarian_demo_agent"]["action"] == "BUY_NO"


def test_auto_decide_cautious_holds_on_low_magnitude():
    # Need to get to fixture with magnitude <= 0.75: fixture[3] is DOWN 0.50
    client.post("/arena/demo-tournament/seed-agents")
    # Advance to tick 3 so next fixture is index 3 (DOWN, 0.50)
    for _ in range(3):
        client.post("/arena/demo-tournament/auto-decide")
        client.post("/arena/demo-tournament/tick")
    resp = client.post("/arena/demo-tournament/auto-decide").json()
    created = {d["agent_id"]: d for d in resp["created_decisions"]}
    # magnitude 0.50 <= 0.75, cautious should HOLD
    assert created["cautious_hold_agent"]["action"] == "HOLD"


def test_auto_decide_returns_round_id():
    client.post("/arena/demo-tournament/seed-agents")
    resp = client.post("/arena/demo-tournament/auto-decide").json()
    assert resp["round_id"] == "demo_round_0001"
    assert "fixture_hint" in resp


# ── Krok 125: Scoring breakdown and round history ─────────────────────────────

def test_tick_result_includes_correct_direction_and_reason():
    client.post("/arena/demo-tournament/seed-agents")
    client.post("/arena/demo-tournament/auto-decide")
    tick = client.post("/arena/demo-tournament/tick").json()
    assert tick["status"] == "ok"
    for ev in tick["evaluated"]:
        assert "correct_direction" in ev
        assert "reason" in ev
        assert isinstance(ev["reason"], str)
        assert len(ev["reason"]) > 0


def test_tick_record_has_agent_breakdown_and_round_hash():
    client.post("/arena/demo-tournament/seed-agents")
    client.post("/arena/demo-tournament/auto-decide")
    client.post("/arena/demo-tournament/tick")
    state = client.get("/arena/demo-tournament/state").json()
    assert "round_history" in state
    assert "latest_round_summary" in state
    assert len(state["round_history"]) == 1
    summary = state["latest_round_summary"]
    assert summary is not None
    assert "agent_breakdown" in summary
    assert "round_hash" in summary
    assert summary["round_hash"].startswith("sha256:")


def test_agent_breakdown_fields():
    client.post("/arena/demo-tournament/seed-agents")
    client.post("/arena/demo-tournament/auto-decide")
    client.post("/arena/demo-tournament/tick")
    state = client.get("/arena/demo-tournament/state").json()
    breakdown = state["latest_round_summary"]["agent_breakdown"]
    assert len(breakdown) == 4
    for entry in breakdown:
        for key in ["agent_id", "action", "fixture_direction", "fixture_magnitude",
                    "score_delta", "correct_direction", "reason"]:
            assert key in entry, f"missing key: {key}"


def test_round_history_grows_with_each_tick():
    client.post("/arena/demo-tournament/seed-agents")
    for _ in range(3):
        client.post("/arena/demo-tournament/auto-decide")
        client.post("/arena/demo-tournament/tick")
    state = client.get("/arena/demo-tournament/state").json()
    assert len(state["round_history"]) == 3


def test_correct_direction_true_for_momentum_on_up_fixture():
    client.post("/arena/demo-tournament/seed-agents")
    client.post("/arena/demo-tournament/auto-decide")
    client.post("/arena/demo-tournament/tick")
    state = client.get("/arena/demo-tournament/state").json()
    breakdown = {e["agent_id"]: e for e in state["latest_round_summary"]["agent_breakdown"]}
    # fixture[0] is UP — momentum BUY_YES is correct
    assert breakdown["momentum_demo_agent"]["correct_direction"] is True
    # contrarian BUY_NO on UP is wrong
    assert breakdown["contrarian_demo_agent"]["correct_direction"] is False


def test_hold_action_correct_direction_is_null():
    client.post("/arena/demo-tournament/seed-agents")
    client.post("/external/agents/register", json={
        "agent_id": "hold_test", "display_name": "Hold Test"
    })
    client.post("/external/decisions", json={"agent_id": "hold_test", "action": "HOLD"})
    client.post("/arena/demo-tournament/auto-decide")
    client.post("/arena/demo-tournament/tick")
    state = client.get("/arena/demo-tournament/state").json()
    history = state["decision_history"]
    hold_entry = next((d for d in history if d["agent_id"] == "hold_test"), None)
    assert hold_entry is not None
    assert hold_entry["correct_direction"] is None


# ── Krok 126: State snapshot includes strategy fields (API contract) ──────────

def test_state_snapshot_agents_have_strategy_fields():
    client.post("/arena/demo-tournament/seed-agents")
    state = client.get("/arena/demo-tournament/state").json()
    for aid, row in state["agents"].items():
        assert "strategy_profile" in row
        assert "risk_style" in row


def test_full_demo_flow_seed_decide_tick_leaderboard():
    """End-to-end judge demo: seed → auto-decide → tick → leaderboard + round history."""
    # 1. Seed
    seed_resp = client.post("/arena/demo-tournament/seed-agents").json()
    assert seed_resp["status"] == "ok"
    assert len(seed_resp["seeded"]) == 4

    # 2. Auto-decide
    ad_resp = client.post("/arena/demo-tournament/auto-decide").json()
    assert len(ad_resp["created_decisions"]) == 4

    # 3. Tick
    tick_resp = client.post("/arena/demo-tournament/tick").json()
    assert tick_resp["status"] == "ok"
    assert tick_resp["decisions_evaluated"] == 4

    # 4. Check state
    state = client.get("/arena/demo-tournament/state").json()
    assert len(state["leaderboard"]) == 4
    assert state["latest_round_summary"] is not None
    assert len(state["latest_round_summary"]["agent_breakdown"]) == 4

    # 5. Scores are non-zero after one tick
    scores = list(state["scores"].values())
    assert any(s != 0 for s in scores)
