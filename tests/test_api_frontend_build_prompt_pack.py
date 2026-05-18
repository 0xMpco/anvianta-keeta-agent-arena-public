from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_frontend_build_prompt_pack_endpoints() -> None:
    client = TestClient(app)

    prompt_pack = client.get("/dashboard/frontend-build-prompt-pack")
    assert prompt_pack.status_code == 200
    payload = prompt_pack.json()
    assert payload["schema_version"] == "agent_arena.frontend_build_prompt_pack.v1"

    prompt_keys = {row["prompt_key"] for row in payload["prompts"]}
    assert "frontend_project_scaffold" in prompt_keys
    assert "proof_anchor_governance_page" in prompt_keys
    assert "final_integration_qa_pass" in prompt_keys

    proof_prompt = next(row for row in payload["prompts"] if row["prompt_key"] == "proof_anchor_governance_page")
    proof_material = " ".join(
        [proof_prompt["prompt_text"], *proof_prompt["design_system_rules"], *proof_prompt["acceptance_criteria"]["criteria"]]
    ).lower()
    assert "disabled" in proof_material
    assert "submit" in proof_material

    manifest = client.get("/dashboard/frontend-build-prompt-pack/manifest")
    assert manifest.status_code == 200
    manifest_payload = manifest.json()
    assert manifest_payload["schema_version"] == "agent_arena.frontend_build_prompt_pack_manifest.v1"
    assert "prompt_pack_hash" in manifest_payload
    assert "manifest_hash" in manifest_payload
