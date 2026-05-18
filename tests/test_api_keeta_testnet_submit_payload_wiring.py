from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_keeta_testnet_submit_payload_wiring_endpoints() -> None:
    client = TestClient(app)

    wiring = client.get("/proof/keeta-testnet-submit-payload-wiring")
    assert wiring.status_code == 200
    body = wiring.json()
    assert body["schema_version"] == "agent_arena.keeta_testnet_submit_payload_wiring.v1"
    assert body["status"]["status"] in {
        "WIRED_DRY_RUN_READY",
        "BLOCKED_NO_VALID_FIXTURE",
        "BLOCKED_UNSAFE_FIXTURE",
        "PLACEHOLDER_ONLY",
    }
    assert body["method"] == "UserClient.setInfo"

    manifest = client.get("/proof/keeta-testnet-submit-payload-wiring/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.keeta_testnet_submit_payload_wiring_manifest.v1"
    assert manifest_body["wiring_hash"].startswith("sha256:")
