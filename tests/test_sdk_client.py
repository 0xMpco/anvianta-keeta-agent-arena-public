from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_arena.sdk.client import ArenaClient


ROOT = Path(__file__).resolve().parents[1]
CONTEXTS = ROOT / "tests" / "fixtures" / "market_context_fixture_v1.jsonl"
AGENTS = ROOT / "runtime" / "agents" / "agents_v1.json"
LEADERBOARD = ROOT / "runtime" / "leaderboard" / "leaderboard_v1.json"
MANIFEST = ROOT / "runtime" / "arena_rounds" / "round_manifest_v1.json"


def _client(tmp_path: Path) -> ArenaClient:
    decisions = tmp_path / "decisions_v1.jsonl"
    return ArenaClient(
        contexts_path=CONTEXTS,
        decisions_path=decisions,
        agents_path=AGENTS,
        leaderboard_path=LEADERBOARD,
        manifest_path=MANIFEST,
    )


def test_client_loads_contexts(tmp_path: Path) -> None:
    client = _client(tmp_path)
    contexts = client.load_contexts()
    assert contexts
    assert contexts[-1].context_id == client.get_latest_context().context_id


def test_client_builds_valid_decision(tmp_path: Path) -> None:
    client = _client(tmp_path)
    ctx = client.get_latest_context()
    decision = client.build_decision(
        agent_id="sdk_no_trade_agent",
        context_id=ctx.context_id,
        action="NO_TRADE",
        confidence=0.8,
        target_exposure=0.0,
        reasoning="Valid SDK alpha no trade decision.",
    )
    assert decision.context_id == ctx.context_id


def test_client_rejects_unknown_context_id(tmp_path: Path) -> None:
    client = _client(tmp_path)
    with pytest.raises(KeyError):
        client.build_decision(
            agent_id="sdk_no_trade_agent",
            context_id="ctx_unknown",
            action="NO_TRADE",
            confidence=0.8,
            target_exposure=0.0,
            reasoning="Unknown context test.",
        )


def test_submit_decision_returns_hash(tmp_path: Path) -> None:
    client = _client(tmp_path)
    ctx = client.get_latest_context()
    decision = client.build_decision(
        agent_id="sdk_no_trade_agent",
        context_id=ctx.context_id,
        action="NO_TRADE",
        confidence=0.75,
        target_exposure=0.0,
        reasoning="Local SDK submit test.",
    )
    result = client.submit_decision(decision)
    assert result["status"] == "ACCEPTED"
    assert str(result["decision_hash"]).startswith("sha256:")


def test_registry_upsert_is_deterministic_no_duplicates(tmp_path: Path) -> None:
    agents_copy = tmp_path / "agents_v1.json"
    agents_copy.write_text(AGENTS.read_text(encoding="utf-8"), encoding="utf-8")
    client = ArenaClient(
        contexts_path=CONTEXTS,
        decisions_path=tmp_path / "decisions_v1.jsonl",
        agents_path=agents_copy,
        leaderboard_path=LEADERBOARD,
        manifest_path=MANIFEST,
    )
    a = client.ensure_sdk_agents_registered()
    b = client.ensure_sdk_agents_registered()
    assert a["status"] == "OK"
    assert b["status"] == "OK"
    payload = json.loads(agents_copy.read_text(encoding="utf-8"))
    ids = [row["agent_id"] for row in payload["agents"]]
    assert ids.count("sdk_no_trade_agent") == 1
    assert ids.count("sdk_momentum_agent") == 1
    assert ids.count("sdk_contrarian_agent") == 1
    assert ids.count("sdk_risk_monk_agent") == 1
    assert ids.count("sdk_trend_rider_agent") == 1
    assert ids.count("sdk_volatility_guard_agent") == 1
    assert ids.count("sdk_range_fade_agent") == 1
