from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_proof_anchor_dashboard_panel_endpoints() -> None:
    client = TestClient(app)

    panel = client.get("/dashboard/proof-anchor-panel")
    assert panel.status_code == 200
    panel_body = panel.json()
    assert panel_body["schema_version"] == "agent_arena.proof_anchor_dashboard_panel.v1"
    assert panel_body["status"]["ui_status"] in {
        "BLOCKED",
        "NEEDS_HUMAN_REVIEW",
        "READY_FOR_TESTNET_REVIEW",
        "PLACEHOLDER_ONLY",
        "SAFE_LOCAL_ONLY",
    }
    assert panel_body["panel_hash"].startswith("sha256:")

    manifest = client.get("/dashboard/proof-anchor-panel/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.proof_anchor_dashboard_panel_manifest.v1"
    assert manifest_body["panel_hash"].startswith("sha256:")
    assert manifest_body["manifest_hash"].startswith("sha256:")
