from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_keeta_testnet_submit_runbook_endpoints() -> None:
    client = TestClient(app)

    runbook = client.get("/proof/keeta-testnet-submit-runbook")
    assert runbook.status_code == 200
    runbook_body = runbook.json()
    assert runbook_body["schema_version"] == "agent_arena.keeta_testnet_submit_runbook.v1"
    assert runbook_body["selected_payload_candidate_type"] == "METADATA_STRING"
    assert runbook_body["expected_sdk_method"] == "UserClient.setInfo"

    manifest = client.get("/proof/keeta-testnet-submit-runbook/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.keeta_testnet_submit_runbook_manifest.v1"
    assert manifest_body["runbook_hash"].startswith("sha256:")
