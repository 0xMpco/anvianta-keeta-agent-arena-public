from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_agent_performance_scorecard_endpoints() -> None:
    client = TestClient(app)

    scorecards = client.get("/dashboard/agent-performance-scorecards")
    assert scorecards.status_code == 200
    payload = scorecards.json()
    assert payload["schema_version"] == "agent_arena.agent_performance_scorecard_build_result.v1"
    assert "scorecards" in payload
    assert "manifest" in payload

    manifest = client.get("/dashboard/agent-performance-scorecards/manifest")
    assert manifest.status_code == 200
    manifest_payload = manifest.json()
    assert manifest_payload["schema_version"] == "agent_arena.agent_performance_scorecard_manifest.v1"
    assert "manifest_hash" in manifest_payload
