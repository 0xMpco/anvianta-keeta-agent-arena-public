from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_health_ok() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["status"] == "ok"
    assert payload["arena_mode"] == "SIGNAL_ARENA_V1"

