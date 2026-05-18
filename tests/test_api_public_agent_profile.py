from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_public_agent_profiles_endpoints() -> None:
    client = TestClient(app)

    profiles = client.get("/dashboard/public-agent-profiles")
    assert profiles.status_code == 200
    payload = profiles.json()
    assert payload["schema_version"] == "agent_arena.public_agent_profile_build_result.v1"
    assert "profiles" in payload

    manifest = client.get("/dashboard/public-agent-profiles/manifest")
    assert manifest.status_code == 200
    manifest_payload = manifest.json()
    assert manifest_payload["schema_version"] == "agent_arena.public_agent_profile_manifest.v1"
    assert "manifest_hash" in manifest_payload


def test_api_public_agent_profile_single_agent_and_missing_404() -> None:
    client = TestClient(app)

    all_profiles = client.get("/dashboard/public-agent-profiles")
    assert all_profiles.status_code == 200
    first_agent = all_profiles.json()["profiles"][0]["agent_id"]

    single = client.get(f"/dashboard/public-agent-profiles/{first_agent}")
    assert single.status_code == 200
    single_payload = single.json()
    assert single_payload["agent_id"] == first_agent

    missing = client.get("/dashboard/public-agent-profiles/agent_id_that_does_not_exist")
    assert missing.status_code == 404
    assert "Unknown agent_id" in missing.json()["detail"]
