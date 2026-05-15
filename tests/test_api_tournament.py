from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_tournament_preview_and_dashboard() -> None:
    client = TestClient(app)
    build = client.post("/tournaments/build-preview")
    assert build.status_code == 200
    body = build.json()
    assert body["status"] == "OK"

    latest = client.get("/tournaments/preview/latest")
    assert latest.status_code == 200
    payload = latest.json()
    assert payload["status"] == "SIMULATED_ONLY"
    assert len(payload["tiers"]) == 4

    dash = client.get("/dashboard/state")
    assert dash.status_code == 200
    d = dash.json()
    assert "tournament_preview" in d
    assert d["tournament_preview"]["status"] == "SIMULATED_ONLY"

