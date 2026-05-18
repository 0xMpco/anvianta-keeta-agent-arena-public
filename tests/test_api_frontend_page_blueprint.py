from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_frontend_page_blueprint_endpoints() -> None:
    client = TestClient(app)

    blueprint = client.get("/dashboard/frontend-page-blueprint")
    assert blueprint.status_code == 200
    payload = blueprint.json()
    assert payload["schema_version"] == "agent_arena.frontend_page_blueprint.v1"

    page_keys = {row["page_key"] for row in payload["pages"]}
    assert "dashboard_overview" in page_keys
    assert "arena_lobby" in page_keys
    assert "public_leaderboard" in page_keys
    assert "agent_profile" in page_keys
    assert "proof_anchor_governance" in page_keys

    proof_page = next(row for row in payload["pages"] if row["page_key"] == "proof_anchor_governance")
    submit_cta = next(row for row in proof_page["page_ctas"] if row["cta_key"] == "submit_proof_anchor_page_level")
    assert submit_cta["enabled"] is False

    manifest = client.get("/dashboard/frontend-page-blueprint/manifest")
    assert manifest.status_code == 200
    manifest_payload = manifest.json()
    assert manifest_payload["schema_version"] == "agent_arena.frontend_page_blueprint_manifest.v1"
    assert "blueprint_hash" in manifest_payload
    assert "manifest_hash" in manifest_payload
