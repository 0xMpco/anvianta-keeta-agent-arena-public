from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.contracts.dashboard_state import DashboardStateV1


def test_dashboard_state_contract_validates() -> None:
    payload = {
        "schema_version": "agent_arena.dashboard_state.v1",
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "project_name": "ANVIANTA",
        "tagline": "The Autonomous Agent Arena",
        "arena_mode": "SIGNAL_ARENA_V1",
        "status_summary": {"overall_status": "LOCAL_DEMO_READY"},
        "agents": [],
        "leaderboard": [],
        "latest_decisions": [],
        "latest_round": {},
        "replay_window": {},
        "proof_layer": {},
        "manifest_chain": {},
        "sdk_status": {},
        "api_status": {},
        "keeta_anchor_preview": {},
        "token_economy_preview": {},
        "tournament_preview": {},
        "reputation_preview": {},
        "activity_aware_leaderboard": {},
        "demo_agent_strategies": [],
        "roadmap_status": {"done": [], "next": []},
        "disclaimers": [],
        "hero_metrics": {},
        "arena_preview": {},
        "leaderboard_preview": {},
        "proof_preview": {},
        "sdk_preview": {},
        "token_preview": {},
        "roadmap_preview": {},
    }
    model = DashboardStateV1.model_validate(payload)
    assert model.project_name == "ANVIANTA"
