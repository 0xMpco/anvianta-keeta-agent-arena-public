from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DemoTradingTournamentProofManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_tournament_proof_manifest.v1"] = (
        "agent_arena.demo_trading_tournament_proof_manifest.v1"
    )
    tournament_id: str = Field(min_length=3, max_length=128)
    season_id: str = Field(min_length=3, max_length=128)
    round_ids: list[str] = Field(default_factory=list)
    artifact_paths: dict[str, str]
    artifact_hashes: dict[str, str]
    leaderboard_hash: str = Field(min_length=8, max_length=200)
    summary_hash: str = Field(min_length=8, max_length=200)
    result_chain_hash: str = Field(min_length=8, max_length=200)
    final_result_hash: str = Field(min_length=8, max_length=200)
    generated_at: datetime
    proof_version: Literal["v1"] = "v1"
    deterministic_replay_note: str = Field(min_length=8, max_length=512)
    no_network_confirmation: bool = True
    no_keeta_submit_confirmation: bool = True
    no_live_trading_confirmation: bool = True
    no_real_funds_confirmation: bool = True
    manifest_hash: str = Field(min_length=8, max_length=200)


class DemoTradingTournamentRoundProof(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_tournament_round_proof.v1"] = (
        "agent_arena.demo_trading_tournament_round_proof.v1"
    )
    tournament_id: str = Field(min_length=3, max_length=128)
    season_id: str = Field(min_length=3, max_length=128)
    round_id: str = Field(min_length=3, max_length=128)
    round_index: int = Field(ge=1)
    markets: list[str] = Field(default_factory=list)
    round_artifact_path: str
    results_artifact_path: str
    round_definition_hash: str = Field(min_length=8, max_length=200)
    round_results_hash: str = Field(min_length=8, max_length=200)
    round_proof_hash: str = Field(min_length=8, max_length=200)


class DemoTradingTournamentLeaderboardProof(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_tournament_leaderboard_proof.v1"] = (
        "agent_arena.demo_trading_tournament_leaderboard_proof.v1"
    )
    tournament_id: str = Field(min_length=3, max_length=128)
    season_id: str = Field(min_length=3, max_length=128)
    leaderboard_artifact_path: str
    leaderboard_artifact_hash: str = Field(min_length=8, max_length=200)
    leaderboard_hash: str = Field(min_length=8, max_length=200)
    entry_count: int = Field(ge=0)
    top_ranked_agent_id: str = Field(min_length=3, max_length=128)
    leaderboard_proof_hash: str = Field(min_length=8, max_length=200)


class DemoTradingTournamentProofBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_trading_tournament_proof_bundle.v1"] = (
        "agent_arena.demo_trading_tournament_proof_bundle.v1"
    )
    generated_at: datetime
    manifest: DemoTradingTournamentProofManifest
    round_proofs: list[DemoTradingTournamentRoundProof] = Field(default_factory=list)
    leaderboard_proof: DemoTradingTournamentLeaderboardProof
    bundle_hash: str = Field(min_length=8, max_length=200)
