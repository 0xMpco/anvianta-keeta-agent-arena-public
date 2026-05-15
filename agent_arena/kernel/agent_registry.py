from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.storage.jsonl_store import read_jsonl


class AgentRegistryEntryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: str = Field(min_length=3)
    display_name: str = Field(min_length=1)
    mode: Literal["SIGNAL_ARENA_V1"]
    starting_equity: float = Field(gt=0.0)
    max_exposure: float = Field(gt=0.0, le=1.0)
    max_drawdown: float = Field(ge=0.0, le=1.0)
    status: Literal["ACTIVE", "DISABLED"]
    created_at: datetime
    metadata: dict[str, Any]


class AgentRegistryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_registry.v1"]
    generated_at: datetime
    agents: list[AgentRegistryEntryV1]


def load_agent_registry(path: Path) -> AgentRegistryV1:
    if not path.exists():
        raise FileNotFoundError(f"Agent registry not found: {path}")
    import json

    payload = json.loads(path.read_text(encoding="utf-8"))
    registry = AgentRegistryV1.model_validate(payload)
    if not registry.agents:
        raise ValueError("Agent registry has no agents.")
    return registry


def active_agents_by_id(path: Path) -> dict[str, AgentRegistryEntryV1]:
    registry = load_agent_registry(path)
    active = [agent for agent in registry.agents if agent.status == "ACTIVE"]
    return {agent.agent_id: agent for agent in active}


def disabled_agents_by_id(path: Path) -> dict[str, AgentRegistryEntryV1]:
    registry = load_agent_registry(path)
    disabled = [agent for agent in registry.agents if agent.status == "DISABLED"]
    return {agent.agent_id: agent for agent in disabled}

