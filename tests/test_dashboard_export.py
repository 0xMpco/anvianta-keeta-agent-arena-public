from __future__ import annotations

from pathlib import Path

from agent_arena.kernel.dashboard_export import build_dashboard_state


ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_export_builds_from_artifacts() -> None:
    state = build_dashboard_state(
        agents_path=ROOT / "runtime" / "agents" / "agents_v1.json",
        leaderboard_path=ROOT / "runtime" / "leaderboard" / "leaderboard_v1.json",
        decisions_path=ROOT / "runtime" / "decisions" / "decisions_v1.jsonl",
        paper_round_result_path=ROOT / "runtime" / "paper_ledger" / "paper_round_result_v1.json",
        round_manifest_path=ROOT / "runtime" / "arena_rounds" / "round_manifest_v1.json",
        manifest_chain_validation_path=ROOT / "runtime" / "arena_rounds" / "manifest_chain_validation_v1.json",
        sdk_demo_result_path=ROOT / "runtime" / "sdk_demo" / "sdk_demo_result_v1.json",
        replay_window_metadata_path=ROOT / "runtime" / "contexts" / "replay_window_metadata_v1.json",
        replay_decisions_path=ROOT / "runtime" / "decisions" / "replay_decisions_v1.jsonl",
        replay_orders_path=ROOT / "runtime" / "replay_runs" / "orders_replay_v1.jsonl",
        replay_fills_path=ROOT / "runtime" / "replay_runs" / "fills_replay_v1.jsonl",
        replay_leaderboard_path=ROOT / "runtime" / "replay_runs" / "replay_leaderboard_v1.json",
        replay_round_result_path=ROOT / "runtime" / "replay_runs" / "replay_round_result_v1.json",
        keeta_anchor_event_path=ROOT / "runtime" / "keeta" / "keeta_anchor_event_v1.json",
        keeta_bridge_dry_run_path=ROOT / "runtime" / "keeta" / "keeta_bridge_dry_run_v1.json",
        token_utility_spec_path=ROOT / "runtime" / "token" / "token_utility_spec_v1.json",
        token_stakes_preview_path=ROOT / "runtime" / "token" / "sample_agent_stakes_v1.json",
        tournament_preview_path=ROOT / "runtime" / "tournaments" / "tournament_preview_v1.json",
        reputation_profiles_path=ROOT / "runtime" / "reputation" / "agent_reputation_profiles_v1.json",
    )
    assert state.schema_version == "agent_arena.dashboard_state.v1"
    assert state.leaderboard_preview["row_count"] >= 1
    assert all("rank" in row for row in state.leaderboard)
    assert state.proof_preview["manifest_hash_full"].startswith("sha256:")
    token = state.token_economy_preview
    assert token["token_symbol"] == "ANVI"
    assert "Keeta" in token["kta_role"]
    done = state.roadmap_status["done"]
    for item in [
        "MarketContextV1",
        "AgentDecisionV1",
        "decision hashing",
        "paper execution",
        "leaderboard",
        "round manifest",
        "manifest chain",
        "SDK alpha",
        "local API boundary",
    ]:
        assert item in done
    assert state.replay_window["data_source_label"] == "Trading Core canonical market context"
    assert "replay_decisions" in state.status_summary
    assert "replay_fills" in state.status_summary
    assert "replay_round_id" in state.replay_window
    assert "keeta_anchor_status" in state.keeta_anchor_preview
    assert "bridge_status" in state.keeta_anchor_preview
    assert "submit_status" in state.keeta_anchor_preview
    assert "tiers" in state.tournament_preview
    assert "top_profiles" in state.reputation_preview
    assert "activity_aware_leaderboard" in state.model_dump(mode="json")
    assert "demo_agent_strategies" in state.model_dump(mode="json")
