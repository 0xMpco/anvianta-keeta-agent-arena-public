from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.agent_registration_api import reset_registration_demo_store
from agent_arena.api.app import app


def setup_function() -> None:
    reset_registration_demo_store()


def test_dashboard_arena_lobby_endpoint_returns_state() -> None:
    client = TestClient(app)
    resp = client.get("/dashboard/arena-lobby")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["schema_version"] == "agent_arena.arena_lobby_state.v1"
    assert len(payload["arena_cards"]) == 2
    arena_types = {row["arena_type"] for row in payload["arena_cards"]}
    assert arena_types == {"SIGNAL_ARENA_V1", "DEMO_ACCOUNT_ARENA_V2"}
