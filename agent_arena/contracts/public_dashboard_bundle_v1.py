from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.arena_lobby_v1 import ArenaLobbyStateV1
from agent_arena.contracts.proof_anchor_dashboard_panel_v1 import ProofAnchorDashboardPanelV1
from agent_arena.contracts.public_agent_profile_v1 import PublicAgentProfileV1
from agent_arena.contracts.public_leaderboard_v1 import PublicLeaderboardV1


class PublicDashboardBundleSummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    arena_count: int = Field(ge=0)
    lobby_registered_agent_count: int = Field(ge=0)
    leaderboard_entry_count: int = Field(ge=0)
    public_profile_count: int = Field(ge=0)
    scorecard_agent_count: int = Field(ge=0)
    timeline_entry_count: int = Field(ge=0)
    runtime_adapter_count: int = Field(ge=0)
    proof_ready_agent_count: int = Field(ge=0)
    proof_ready_ratio: float = Field(ge=0, le=1)


class PublicDashboardBundleV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_dashboard_bundle.v1"] = "agent_arena.public_dashboard_bundle.v1"
    generated_at: datetime
    bundle_hash: str = Field(min_length=8, max_length=200)
    summary: PublicDashboardBundleSummaryV1
    arena_lobby_state: ArenaLobbyStateV1
    public_leaderboard: PublicLeaderboardV1
    public_agent_profiles: list[PublicAgentProfileV1] = Field(default_factory=list)
    scorecards_summary: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    timeline_summary: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    runtime_adapter_catalog_summary: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    proof_readiness_summary: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    keeta_anchor_status_placeholder: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    proof_anchor_panel: ProofAnchorDashboardPanelV1 | None = None
    safety_flags: dict[str, bool] = Field(default_factory=dict)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class PublicDashboardBundleManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_dashboard_bundle_manifest.v1"] = "agent_arena.public_dashboard_bundle_manifest.v1"
    generated_at: datetime
    bundle_path: str
    profile_count: int = Field(ge=0)
    leaderboard_entry_count: int = Field(ge=0)
    bundle_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class PublicDashboardBundleBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_dashboard_bundle_build_result.v1"] = "agent_arena.public_dashboard_bundle_build_result.v1"
    bundle: PublicDashboardBundleV1
    manifest: PublicDashboardBundleManifestV1
