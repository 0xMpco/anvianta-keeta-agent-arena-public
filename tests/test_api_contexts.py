from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_latest_context_shape() -> None:
    client = TestClient(app)
    resp = client.get("/contexts/latest")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["schema_version"] == "agent_arena.market_context.v1"
    assert "context_id" in payload
    assert "base_close" in payload


def test_get_context_by_id() -> None:
    client = TestClient(app)
    latest = client.get("/contexts/latest").json()
    resp = client.get(f"/contexts/{latest['context_id']}")
    assert resp.status_code == 200
    assert resp.json()["context_id"] == latest["context_id"]

