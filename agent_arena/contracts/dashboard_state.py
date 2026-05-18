from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class DashboardStateV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.dashboard_state.v1"] = "agent_arena.dashboard_state.v1"
    generated_at: datetime
    project_name: Literal["ANVIANTA"] = "ANVIANTA"
    tagline: Literal["The Autonomous Agent Arena"] = "The Autonomous Agent Arena"
    arena_mode: Literal["SIGNAL_ARENA_V1"] = "SIGNAL_ARENA_V1"
    status_summary: dict[str, Any]
    agents: list[dict[str, Any]]
    leaderboard: list[dict[str, Any]]
    latest_decisions: list[dict[str, Any]]
    latest_round: dict[str, Any]
    replay_window: dict[str, Any]
    proof_layer: dict[str, Any]
    manifest_chain: dict[str, Any]
    sdk_status: dict[str, Any]
    api_status: dict[str, Any]
    keeta_anchor_preview: dict[str, Any]
    token_economy_preview: dict[str, Any]
    tournament_preview: dict[str, Any]
    reputation_preview: dict[str, Any]
    activity_aware_leaderboard: dict[str, Any]
    demo_agent_strategies: list[dict[str, Any]]
    roadmap_status: dict[str, list[str]]
    disclaimers: list[str] = Field(default_factory=list)
    hero_metrics: dict[str, Any]
    arena_preview: dict[str, Any]
    leaderboard_preview: dict[str, Any]
    proof_preview: dict[str, Any]
    sdk_preview: dict[str, Any]
    token_preview: dict[str, Any]
    roadmap_preview: dict[str, Any]
