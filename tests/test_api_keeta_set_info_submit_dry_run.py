from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_keeta_set_info_submit_dry_run_endpoints() -> None:
    client = TestClient(app)

    dry_run = client.get("/proof/keeta-set-info-submit-dry-run")
    assert dry_run.status_code == 200
    dry_run_body = dry_run.json()
    assert dry_run_body["schema_version"] == "agent_arena.keeta_set_info_submit_dry_run.v1"
    assert dry_run_body["project"] == "ANVIANTA"
    assert dry_run_body["preview"]["sdk_method"] == "setInfo"

    manifest = client.get("/proof/keeta-set-info-submit-dry-run/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.keeta_set_info_submit_dry_run_manifest.v1"
    assert manifest_body["dry_run_hash"].startswith("sha256:")
