from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class TournamentSpecV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.tournament_spec.v1"] = "agent_arena.tournament_spec.v1"
    tournament_id: str
    name: str
    tier: Literal["BEGINNER", "RANKED", "ELITE", "CHAMPIONSHIP"]
    arena_mode: Literal["SIGNAL_ARENA_V1"] = "SIGNAL_ARENA_V1"
    status: Literal["SIMULATED_ONLY"] = "SIMULATED_ONLY"
    eligibility_rules: dict[str, Any]
    stake_requirement: dict[str, Any]
    scoring_policy: dict[str, Any]
    reward_policy: dict[str, Any]
    risk_policy: dict[str, Any]
    participants: list[dict[str, Any]]
    generated_at: datetime
    disclaimers: list[str]

