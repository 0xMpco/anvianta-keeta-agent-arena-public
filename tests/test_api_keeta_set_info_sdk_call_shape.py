from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_keeta_set_info_sdk_call_shape_endpoints() -> None:
    client = TestClient(app)

    shape = client.get("/proof/keeta-set-info-sdk-call-shape")
    assert shape.status_code == 200
    shape_body = shape.json()
    assert shape_body["schema_version"] == "agent_arena.keeta_set_info_sdk_call_shape.v1"
    assert shape_body["status"]["status"] in {
        "VERIFIED",
        "PARTIALLY_VERIFIED",
        "NOT_FOUND",
        "AMBIGUOUS",
        "PLACEHOLDER_ONLY",
        "BLOCKED",
    }
    assert shape_body["no_submit_performed"] is True

    manifest = client.get("/proof/keeta-set-info-sdk-call-shape/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.keeta_set_info_sdk_call_shape_manifest.v1"
    assert manifest_body["call_shape_hash"].startswith("sha256:")
