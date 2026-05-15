from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class RoundManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.round_manifest.v1"] = "agent_arena.round_manifest.v1"
    round_id: str
    generated_at: datetime
    arena_mode: Literal["SIGNAL_ARENA_V1"] = "SIGNAL_ARENA_V1"

    context_fixture_path: str
    context_fixture_sha256: str
    decisions_path: str
    decisions_sha256: str
    orders_path: str
    orders_sha256: str
    fills_path: str
    fills_sha256: str
    account_snapshots_path: str
    account_snapshots_sha256: str
    agent_registry_path: str
    agent_registry_sha256: str
    leaderboard_path: str
    leaderboard_sha256: str

    config: dict[str, Any]
    config_sha256: str
    previous_round_manifest_hash: str | None = None
    round_manifest_hash: str = Field(min_length=16)
    notes: list[str]

