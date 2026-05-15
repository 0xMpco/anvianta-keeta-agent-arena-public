from __future__ import annotations

from pathlib import Path

from agent_arena.sdk.client import ArenaClient
from examples import contrarian_agent, momentum_agent, no_trade_agent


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


def test_example_agents_produce_valid_decisions(tmp_path: Path, monkeypatch) -> None:
    client = _client(tmp_path)
    monkeypatch.setattr(no_trade_agent, "ArenaClient", lambda: client)
    monkeypatch.setattr(momentum_agent, "ArenaClient", lambda: client)
    monkeypatch.setattr(contrarian_agent, "ArenaClient", lambda: client)

    a = no_trade_agent.run()
    b = momentum_agent.run()
    c = contrarian_agent.run()

    assert a["status"] == "ACCEPTED"
    assert b["status"] == "ACCEPTED"
    assert c["status"] == "ACCEPTED"
    assert a["action"] == "NO_TRADE"
    assert b["action"] in {"LONG", "SHORT"}
    assert c["action"] in {"LONG", "SHORT"}
    assert b["action"] != c["action"]

