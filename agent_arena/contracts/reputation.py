from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class AgentReputationV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.reputation.v1"] = "agent_arena.reputation.v1"
    agent_id: str
    display_name: str
    reputation_score: float
    reputation_tier: Literal["UNRANKED", "REGISTERED", "VERIFIED", "CONSISTENT", "ELITE_CANDIDATE"]
    performance_score: float
    risk_score: float
    consistency_score: float
    stake_support_score: float
    tournament_score: float
    violation_penalty: float
    completed_rounds: int
    replay_stats: dict[str, Any]
    badges: list[str]
    warnings: list[str]
    generated_at: datetime
    disclaimers: list[str]

