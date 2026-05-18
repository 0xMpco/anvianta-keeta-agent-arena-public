from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_keeta_testnet_manual_submit_executor_endpoints() -> None:
    client = TestClient(app)

    status = client.get("/proof/keeta-testnet-manual-submit-executor/status")
    assert status.status_code == 200
    status_body = status.json()
    assert status_body["schema_version"] == "agent_arena.keeta_testnet_manual_submit_result.v1"
    assert status_body["status"]["status"] in {
        "DRY_RUN_ONLY",
        "BLOCKED_BY_ENV_GATES",
        "BLOCKED_BY_PREFLIGHT",
        "BLOCKED_MISSING_SIGNER_CONFIG",
        "BLOCKED_INVALID_SIGNER_FORMAT",
        "BLOCKED_UNSAFE_PAYLOAD",
        "SDK_METHOD_UNAVAILABLE",
        "SUBMIT_ATTEMPTED",
        "SUBMIT_SUCCEEDED",
        "SUBMIT_FAILED",
    }

    manifest = client.get("/proof/keeta-testnet-manual-submit-executor/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.keeta_testnet_manual_submit_manifest.v1"
    assert manifest_body["result_hash"].startswith("sha256:")
