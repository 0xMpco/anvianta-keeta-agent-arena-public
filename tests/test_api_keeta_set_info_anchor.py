from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_keeta_set_info_anchor_endpoints() -> None:
    client = TestClient(app)

    payload = client.get("/proof/keeta-set-info-anchor/payload")
    assert payload.status_code == 200
    payload_body = payload.json()
    assert payload_body["schema_version"] == "agent_arena.keeta_set_info_anchor_payload.v1"
    assert payload_body["project"] == "ANVIANTA"
    assert payload_body["anchor_type"] == "SET_INFO_METADATA"

    manifest = client.get("/proof/keeta-set-info-anchor/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.keeta_set_info_anchor_manifest.v1"
    assert manifest_body["validation_ok"] is True
