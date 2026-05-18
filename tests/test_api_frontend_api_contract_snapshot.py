from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_frontend_api_contract_snapshot_endpoints() -> None:
    client = TestClient(app)

    snapshot = client.get("/dashboard/frontend-api-contract")
    assert snapshot.status_code == 200
    payload = snapshot.json()
    assert payload["schema_version"] == "agent_arena.frontend_api_contract_snapshot.v1"
    assert payload["recommended_primary_endpoint"] == "/dashboard/public-bundle"
    endpoint_paths = {row["path"] for row in payload["endpoints"]}
    assert "/dashboard/public-bundle" in endpoint_paths
    assert "/dashboard/public-bundle/manifest" in endpoint_paths
    assert "/dashboard/proof-anchor-panel" in endpoint_paths

    manifest = client.get("/dashboard/frontend-api-contract/manifest")
    assert manifest.status_code == 200
    manifest_payload = manifest.json()
    assert manifest_payload["schema_version"] == "agent_arena.frontend_api_contract_snapshot_manifest.v1"
    assert "snapshot_hash" in manifest_payload
    assert "manifest_hash" in manifest_payload
