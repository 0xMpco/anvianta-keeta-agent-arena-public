from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_keeta_set_info_submit_readiness_gate_endpoints() -> None:
    client = TestClient(app)

    gate = client.get("/proof/keeta-set-info-submit-readiness-gate")
    assert gate.status_code == 200
    gate_body = gate.json()
    assert gate_body["schema_version"] == "agent_arena.keeta_set_info_submit_readiness_gate.v1"
    assert gate_body["project"] == "ANVIANTA"
    assert gate_body["status"]["status"] in {
        "BLOCKED",
        "REVIEW_REQUIRED",
        "REVIEW_READY",
        "TESTNET_READY",
        "INVALID_CONFIGURATION",
        "PLACEHOLDER_ONLY",
    }

    manifest = client.get("/proof/keeta-set-info-submit-readiness-gate/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.keeta_set_info_submit_readiness_manifest.v1"
    assert manifest_body["readiness_gate_hash"].startswith("sha256:")
