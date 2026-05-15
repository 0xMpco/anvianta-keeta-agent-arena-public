from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_reputation_endpoints() -> None:
    client = TestClient(app)

    built = client.post("/reputation/build-profiles")
    assert built.status_code == 200
    assert built.json()["status"] == "OK"

    latest = client.get("/reputation/profiles/latest")
    assert latest.status_code == 200
    payload = latest.json()
    assert payload["status"] == "LOCAL_V0_ONLY"
    assert len(payload["profiles"]) >= 1

    row = payload["profiles"][0]
    by_agent = client.get(f"/reputation/agents/{row['agent_id']}")
    assert by_agent.status_code == 200
    assert by_agent.json()["agent_id"] == row["agent_id"]
