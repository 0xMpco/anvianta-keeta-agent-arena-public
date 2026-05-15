from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_leaderboard_returns_rows() -> None:
    client = TestClient(app)
    resp = client.get("/leaderboard")
    assert resp.status_code == 200
    payload = resp.json()
    assert "rows" in payload
    assert isinstance(payload["rows"], list)


def test_manifest_and_chain_validation() -> None:
    client = TestClient(app)
    m = client.get("/manifest/latest")
    assert m.status_code == 200
    assert str(m.json().get("round_manifest_hash", "")).startswith("sha256:")

    c = client.get("/manifest-chain/validate")
    assert c.status_code == 200
    assert c.json()["status"] == "PASS"


def test_demo_endpoint_success() -> None:
    client = TestClient(app)
    resp = client.post("/demo/run-sdk-demo")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["status"] == "OK"
    assert payload["manifest_chain_status"] == "PASS"

