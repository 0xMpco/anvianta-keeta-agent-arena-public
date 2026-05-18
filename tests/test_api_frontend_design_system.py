from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_frontend_design_system_endpoints() -> None:
    client = TestClient(app)

    design_system = client.get("/dashboard/frontend-design-system")
    assert design_system.status_code == 200
    payload = design_system.json()
    assert payload["schema_version"] == "agent_arena.frontend_design_system.v1"
    assert payload["brand_guidance"]["brand_name"] == "ANVIANTA"
    assert payload["brand_guidance"]["tagline"] == "The Autonomous Agent Arena"
    assert "Built on Keeta Network blockchain" in payload["brand_guidance"]["hero_copy_requirements"]
    component_keys = {row["component_key"] for row in payload["component_styles"]}
    assert "cards" in component_keys
    assert "buttons" in component_keys
    assert "badges" in component_keys
    assert "tables" in component_keys
    assert "proof_panel" in component_keys

    manifest = client.get("/dashboard/frontend-design-system/manifest")
    assert manifest.status_code == 200
    manifest_payload = manifest.json()
    assert manifest_payload["schema_version"] == "agent_arena.frontend_design_system_manifest.v1"
    assert "design_system_hash" in manifest_payload
    assert "manifest_hash" in manifest_payload
