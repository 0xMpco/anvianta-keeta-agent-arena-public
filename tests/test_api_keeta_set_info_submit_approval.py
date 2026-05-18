from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_keeta_set_info_submit_approval_endpoints() -> None:
    client = TestClient(app)

    artifact = client.get("/proof/keeta-set-info-submit-approval")
    assert artifact.status_code == 200
    artifact_body = artifact.json()
    assert artifact_body["schema_version"] == "agent_arena.keeta_set_info_submit_approval_artifact.v1"
    assert artifact_body["human_approval_required"] is True
    assert artifact_body["human_approved"] is False

    manifest = client.get("/proof/keeta-set-info-submit-approval/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.keeta_set_info_submit_approval_manifest.v1"
    assert manifest_body["approval_artifact_hash"].startswith("sha256:")
