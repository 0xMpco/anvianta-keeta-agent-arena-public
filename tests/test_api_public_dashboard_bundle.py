from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_public_dashboard_bundle_endpoints() -> None:
    client = TestClient(app)

    bundle = client.get("/dashboard/public-bundle")
    assert bundle.status_code == 200
    payload = bundle.json()
    assert payload["schema_version"] == "agent_arena.public_dashboard_bundle.v1"
    assert "arena_lobby_state" in payload
    assert "public_leaderboard" in payload
    assert "public_agent_profiles" in payload
    assert "proof_anchor_panel" in payload
    assert payload["proof_anchor_panel"]["status"]["ui_status"] in {
        "BLOCKED",
        "NEEDS_HUMAN_REVIEW",
        "READY_FOR_TESTNET_REVIEW",
        "PLACEHOLDER_ONLY",
        "SAFE_LOCAL_ONLY",
    }
    assert payload["proof_anchor_panel"]["no_submit_confirmation"] is True
    assert "next_recommended_action" in payload["proof_anchor_panel"]

    manifest = client.get("/dashboard/public-bundle/manifest")
    assert manifest.status_code == 200
    manifest_payload = manifest.json()
    assert manifest_payload["schema_version"] == "agent_arena.public_dashboard_bundle_manifest.v1"
    assert "manifest_hash" in manifest_payload
