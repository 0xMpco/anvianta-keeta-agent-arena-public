from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_keeta_testnet_submit_preflight_snapshot_endpoints() -> None:
    client = TestClient(app)

    snapshot = client.get("/proof/keeta-testnet-submit-preflight-snapshot")
    assert snapshot.status_code == 200
    snapshot_body = snapshot.json()
    assert snapshot_body["schema_version"] == "agent_arena.keeta_testnet_submit_preflight_snapshot.v1"
    assert snapshot_body["selected_payload_candidate_type"] == "METADATA_STRING"
    assert snapshot_body["expected_sdk_method"] == "UserClient.setInfo"
    assert snapshot_body["status"]["status"] in {
        "NOT_READY",
        "READY_FOR_MANUAL_REVIEW",
        "READY_FOR_MANUAL_TESTNET_ATTEMPT",
        "BLOCKED",
        "PLACEHOLDER_ONLY",
    }

    manifest = client.get("/proof/keeta-testnet-submit-preflight-snapshot/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.keeta_testnet_submit_preflight_manifest.v1"
    assert manifest_body["preflight_snapshot_hash"].startswith("sha256:")
