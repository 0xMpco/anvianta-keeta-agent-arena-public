from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_token_utility_endpoints_and_dashboard_preview() -> None:
    client = TestClient(app)
    build = client.post("/token/build-utility-spec")
    assert build.status_code == 200
    assert build.json()["status"] == "OK"

    spec = client.get("/token/utility-spec/latest")
    assert spec.status_code == 200
    payload = spec.json()
    assert payload["status"] == "NOT_LAUNCHED"

    stakes = client.get("/token/stakes/preview")
    assert stakes.status_code == 200
    assert stakes.json()["records"][0]["stake_status"] == "SIMULATED_ONLY"

    dashboard = client.get("/dashboard/state")
    assert dashboard.status_code == 200
    d = dashboard.json()
    assert "token_preview" in d
    assert d["token_preview"]["anvi_launch_status"] == "NOT_LAUNCHED"

