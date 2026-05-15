from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_dashboard_state_endpoint() -> None:
    client = TestClient(app)
    resp = client.get("/dashboard/state")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["schema_version"] == "agent_arena.dashboard_state.v1"
    assert payload["project_name"] == "ANVIANTA"
    assert "hero_metrics" in payload

