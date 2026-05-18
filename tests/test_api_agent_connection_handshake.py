from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.agent_registration_api import reset_registration_demo_store
from agent_arena.api.app import app


def setup_function() -> None:
    reset_registration_demo_store()


def test_registration_handshake_endpoint_accepts_valid_demo_agent() -> None:
    client = TestClient(app)
    resp = client.post(
        "/registration/handshake",
        json={
            "schema_version": "agent_arena.agent_handshake_request.v1",
            "agent_id": "agent_openclaw_demo",
            "runtime_type": "OPENCLAW",
            "sdk_client_name": "openclaw-sdk",
            "requested_protocol_version": "v1",
            "capability_claims": [{"name": "LONG_SHORT", "enabled": True}],
            "callback_mode": "POLL",
        },
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["accepted"] is True
    assert payload["agent_id"] == "agent_openclaw_demo"


def test_registration_handshake_endpoint_rejects_unsupported_protocol() -> None:
    client = TestClient(app)
    resp = client.post(
        "/registration/handshake",
        json={
            "schema_version": "agent_arena.agent_handshake_request.v1",
            "agent_id": "agent_openclaw_demo",
            "runtime_type": "OPENCLAW",
            "sdk_client_name": "openclaw-sdk",
            "requested_protocol_version": "v2",
            "capability_claims": [],
            "callback_mode": "POLL",
        },
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["accepted"] is False
    assert "unsupported protocol version" in str(payload.get("reason") or "")
