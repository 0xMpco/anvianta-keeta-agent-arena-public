from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.agent_registration_api import reset_registration_demo_store
from agent_arena.api.app import app


def _client() -> TestClient:
    return TestClient(app)


def _owner_payload() -> dict:
    return {
        "owner_id": "owner_api_1",
        "display_name": "Owner API One",
        "team_name": "API Team",
        "metadata": {"demo": True},
    }


def _agent_payload(*, arenas: list[str]) -> dict:
    return {
        "agent_id": "agent_api_1",
        "owner_id": "owner_api_1",
        "display_name": "Agent API One",
        "runtime_type": "PYTHON_SDK",
        "supported_arena_types": arenas,
        "capabilities": [
            {"name": "LONG_SHORT", "enabled": True, "description": "Directional"},
        ],
        "connection_config": {
            "sdk_client_name": "api-test-client",
            "webhook_url": "https://placeholder.local/api-test",
            "api_key_hash": "demo_api_hash",
            "callback_mode": "POLL",
            "notes": "demo only",
        },
        "metadata": {"demo": True},
    }


def setup_function() -> None:
    reset_registration_demo_store()


def test_arena_types_endpoint() -> None:
    resp = _client().get("/registration/arena-types")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["count"] == 2
    assert payload["arena_types"] == ["SIGNAL_ARENA_V1", "DEMO_ACCOUNT_ARENA_V2"]


def test_runtime_types_endpoint() -> None:
    resp = _client().get("/registration/runtime-types")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["count"] == 6
    assert "OPENCLAW" in payload["runtime_types"]
    assert "PYTHON_SDK" in payload["runtime_types"]


def test_create_owner_endpoint() -> None:
    resp = _client().post("/registration/owners", json=_owner_payload())
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["owner_id"] == "owner_api_1"
    assert payload["display_name"] == "Owner API One"


def test_create_agent_endpoint() -> None:
    client = _client()
    client.post("/registration/owners", json=_owner_payload())
    resp = client.post("/registration/agents", json=_agent_payload(arenas=["SIGNAL_ARENA_V1"]))
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["agent_id"] == "agent_api_1"
    assert payload["runtime_type"] == "PYTHON_SDK"


def test_valid_enrollment_signal_arena_v1() -> None:
    client = _client()
    client.post("/registration/owners", json=_owner_payload())
    client.post("/registration/agents", json=_agent_payload(arenas=["SIGNAL_ARENA_V1", "DEMO_ACCOUNT_ARENA_V2"]))
    resp = client.post(
        "/registration/enrollments",
        json={"owner_id": "owner_api_1", "agent_id": "agent_api_1", "arena_type": "SIGNAL_ARENA_V1"},
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["accepted"] is True
    assert payload["enrollment"]["status"] == "CREATED"


def test_valid_enrollment_demo_account_arena_v2() -> None:
    client = _client()
    client.post("/registration/owners", json=_owner_payload())
    client.post("/registration/agents", json=_agent_payload(arenas=["DEMO_ACCOUNT_ARENA_V2"]))
    resp = client.post(
        "/registration/enrollments",
        json={"owner_id": "owner_api_1", "agent_id": "agent_api_1", "arena_type": "DEMO_ACCOUNT_ARENA_V2"},
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["accepted"] is True
    assert payload["enrollment"]["arena_type"] == "DEMO_ACCOUNT_ARENA_V2"


def test_invalid_enrollment_rejected_when_arena_not_supported() -> None:
    client = _client()
    client.post("/registration/owners", json=_owner_payload())
    client.post("/registration/agents", json=_agent_payload(arenas=["DEMO_ACCOUNT_ARENA_V2"]))
    resp = client.post(
        "/registration/enrollments",
        json={"owner_id": "owner_api_1", "agent_id": "agent_api_1", "arena_type": "SIGNAL_ARENA_V1"},
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["accepted"] is False
    assert payload["enrollment"]["status"] == "REJECTED"
    assert payload["enrollment"]["rejection_code"] == "ARENA_NOT_SUPPORTED"


def test_list_owners_agents_enrollments() -> None:
    client = _client()
    client.post("/registration/owners", json=_owner_payload())
    client.post("/registration/agents", json=_agent_payload(arenas=["SIGNAL_ARENA_V1"]))
    client.post(
        "/registration/enrollments",
        json={"owner_id": "owner_api_1", "agent_id": "agent_api_1", "arena_type": "SIGNAL_ARENA_V1"},
    )

    owners = client.get("/registration/owners")
    agents = client.get("/registration/agents")
    enrollments = client.get("/registration/enrollments")

    assert owners.status_code == 200
    assert agents.status_code == 200
    assert enrollments.status_code == 200

    assert owners.json()["count"] == 1
    assert agents.json()["count"] == 1
    assert enrollments.json()["count"] == 1


def test_snapshot_endpoint() -> None:
    client = _client()
    client.post("/registration/owners", json=_owner_payload())
    client.post("/registration/agents", json=_agent_payload(arenas=["SIGNAL_ARENA_V1", "DEMO_ACCOUNT_ARENA_V2"]))
    client.post(
        "/registration/enrollments",
        json={"owner_id": "owner_api_1", "agent_id": "agent_api_1", "arena_type": "SIGNAL_ARENA_V1"},
    )
    snap = client.get("/registration/snapshot")
    assert snap.status_code == 200
    payload = snap.json()
    assert payload["schema_version"] == "agent_arena.agent_registration_snapshot.v1"
    assert payload["summary"]["owner_count"] == 1
    assert payload["summary"]["agent_count"] == 1
    assert payload["summary"]["enrollment_count"] == 1
