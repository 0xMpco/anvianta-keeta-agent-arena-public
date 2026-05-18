from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_keeta_set_info_account_info_fixture_endpoints() -> None:
    client = TestClient(app)

    fixture = client.get("/proof/keeta-set-info-account-info-fixture")
    assert fixture.status_code == 200
    fixture_body = fixture.json()
    assert fixture_body["schema_version"] == "agent_arena.keeta_set_info_account_info_fixture.v1"
    assert fixture_body["status"]["status"] in {
        "FIXTURE_READY",
        "PARTIALLY_READY",
        "BLOCKED_BY_UNKNOWN_SHAPE",
        "INVALID_CANDIDATE",
        "PLACEHOLDER_ONLY",
    }
    assert fixture_body["no_submit_performed"] is True

    manifest = client.get("/proof/keeta-set-info-account-info-fixture/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.keeta_set_info_account_info_fixture_manifest.v1"
    assert manifest_body["fixture_hash"].startswith("sha256:")
