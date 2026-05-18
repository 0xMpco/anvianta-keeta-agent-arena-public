from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_public_leaderboard_endpoints() -> None:
    client = TestClient(app)

    leaderboard = client.get("/dashboard/public-leaderboard")
    assert leaderboard.status_code == 200
    payload = leaderboard.json()
    assert payload["schema_version"] == "agent_arena.public_leaderboard.v1"
    assert "entries" in payload

    manifest = client.get("/dashboard/public-leaderboard/manifest")
    assert manifest.status_code == 200
    manifest_payload = manifest.json()
    assert manifest_payload["schema_version"] == "agent_arena.public_leaderboard_manifest.v1"
    assert "manifest_hash" in manifest_payload
