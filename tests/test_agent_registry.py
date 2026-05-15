from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_arena.kernel.agent_registry import active_agents_by_id, load_agent_registry


REGISTRY_PATH = Path(__file__).resolve().parents[1] / "runtime" / "agents" / "agents_v1.json"


def test_registry_loads_valid_agents() -> None:
    registry = load_agent_registry(REGISTRY_PATH)
    assert registry.schema_version == "agent_arena.agent_registry.v1"
    assert len(registry.agents) >= 3
    ids = {agent.agent_id for agent in registry.agents}
    assert {"sample_agent_no_trade", "sample_agent_long", "sample_agent_short"}.issubset(ids)


def test_disabled_agent_ignored(tmp_path: Path) -> None:
    payload = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    payload["agents"][0]["status"] = "DISABLED"
    p = tmp_path / "registry_disabled.json"
    p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    active = active_agents_by_id(p)
    assert payload["agents"][0]["agent_id"] not in active


def test_missing_agent_metadata_fails_clearly(tmp_path: Path) -> None:
    payload = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    del payload["agents"][0]["metadata"]
    p = tmp_path / "registry_bad.json"
    p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    with pytest.raises(Exception):
        load_agent_registry(p)

