from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_registration_runtime_adapters_endpoint() -> None:
    client = TestClient(app)
    resp = client.get("/registration/runtime-adapters")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["schema_version"] == "agent_arena.agent_runtime_adapter_catalog.v1"
    runtimes = {row["runtime_type"] for row in payload["specs"]}
    assert "OPENCLAW" in runtimes
    assert "HERMES" in runtimes
