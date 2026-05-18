from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_proof_anchor_governance_bundle_endpoints() -> None:
    client = TestClient(app)

    bundle = client.get("/proof/anchor-governance-bundle")
    assert bundle.status_code == 200
    bundle_body = bundle.json()
    assert bundle_body["schema_version"] == "agent_arena.proof_anchor_governance_bundle.v1"
    assert bundle_body["project"] == "ANVIANTA"
    assert "summary" in bundle_body

    manifest = client.get("/proof/anchor-governance-bundle/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.proof_anchor_governance_manifest.v1"
    assert manifest_body["governance_bundle_hash"].startswith("sha256:")
