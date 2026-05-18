from __future__ import annotations

from pathlib import Path

from agent_arena.sdk.client import ArenaClient
from examples import contrarian_agent, momentum_agent, no_trade_agent, range_fade_agent, risk_monk_agent, trend_rider_agent, volatility_guard_agent


ROOT = Path(__file__).resolve().parents[1]
CONTEXTS = ROOT / "tests" / "fixtures" / "market_context_fixture_v1.jsonl"
AGENTS = ROOT / "runtime" / "agents" / "agents_v1.json"
LEADERBOARD = ROOT / "runtime" / "leaderboard" / "leaderboard_v1.json"
MANIFEST = ROOT / "runtime" / "arena_rounds" / "round_manifest_v1.json"


def _client(tmp_path: Path) -> ArenaClient:
    return ArenaClient(
        contexts_path=CONTEXTS,
        decisions_path=tmp_path / "decisions_v1.jsonl",
        agents_path=AGENTS,
        leaderboard_path=LEADERBOARD,
        manifest_path=MANIFEST,
    )


def test_all_demo_agents_produce_valid_deterministic_decisions(tmp_path: Path, monkeypatch) -> None:
    client = _client(tmp_path)
    for mod in [
        no_trade_agent,
        momentum_agent,
        contrarian_agent,
        risk_monk_agent,
        trend_rider_agent,
        volatility_guard_agent,
        range_fade_agent,
    ]:
        monkeypatch.setattr(mod, "ArenaClient", lambda: client)

    outputs = [
        no_trade_agent.run(),
        momentum_agent.run(),
        contrarian_agent.run(),
        risk_monk_agent.run(),
        trend_rider_agent.run(),
        volatility_guard_agent.run(),
        range_fade_agent.run(),
    ]

    assert all(row["status"] == "ACCEPTED" for row in outputs)
    actions = {row["agent_id"]: row["action"] for row in outputs}
    assert actions["sdk_no_trade_agent"] == "NO_TRADE"
    assert actions["sdk_momentum_agent"] in {"LONG", "SHORT"}
    assert actions["sdk_contrarian_agent"] in {"LONG", "SHORT"}
    assert actions["sdk_momentum_agent"] != actions["sdk_contrarian_agent"]
