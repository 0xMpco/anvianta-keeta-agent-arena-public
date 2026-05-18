from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_keeta_testnet_submit_sandbox_endpoints() -> None:
    client = TestClient(app)

    status = client.get("/proof/keeta-testnet-submit-sandbox/status")
    assert status.status_code == 200
    status_body = status.json()
    assert status_body["schema_version"] == "agent_arena.keeta_testnet_submit_sandbox_result.v1"
    assert status_body["mode"] in {"DRY_RUN_ONLY", "EXPLICIT_TESTNET_SUBMIT_ENABLED"}
    assert status_body["status"]["status"] in {
        "DRY_RUN_ONLY",
        "BLOCKED_BY_ENV_GATES",
        "READY_FOR_EXPLICIT_TESTNET_SUBMIT",
        "SUBMIT_ATTEMPTED",
        "SUBMIT_SUCCEEDED",
        "SUBMIT_FAILED",
        "SDK_METHOD_UNAVAILABLE",
        "INVALID_APPROVAL_ARTIFACT",
        "INVALID_PAYLOAD",
    }

    manifest = client.get("/proof/keeta-testnet-submit-sandbox/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.keeta_testnet_submit_sandbox_manifest.v1"
    assert manifest_body["result_hash"].startswith("sha256:")
