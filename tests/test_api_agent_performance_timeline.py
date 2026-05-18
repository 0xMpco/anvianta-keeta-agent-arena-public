from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_agent_performance_timeline_endpoints() -> None:
    client = TestClient(app)
    timeline = client.get("/dashboard/agent-performance-timeline")
    assert timeline.status_code == 200
    timeline_payload = timeline.json()
    assert timeline_payload["schema_version"] == "agent_arena.agent_performance_timeline.v1"
    assert "entries" in timeline_payload
    assert "per_agent_summaries" in timeline_payload

    manifest = client.get("/dashboard/agent-performance-timeline/manifest")
    assert manifest.status_code == 200
    manifest_payload = manifest.json()
    assert manifest_payload["schema_version"] == "agent_arena.agent_performance_timeline_manifest.v1"
    assert "timeline_hash" in manifest_payload
