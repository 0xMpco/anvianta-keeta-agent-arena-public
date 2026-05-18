from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_keeta_set_info_submit_planner_endpoints() -> None:
    client = TestClient(app)

    plan = client.get("/proof/keeta-set-info-submit-plan")
    assert plan.status_code == 200
    plan_body = plan.json()
    assert plan_body["schema_version"] == "agent_arena.keeta_set_info_submit_plan.v1"
    assert plan_body["project"] == "ANVIANTA"
    assert plan_body["status"]["status"] in {
        "DRY_RUN_READY",
        "INVALID_PAYLOAD",
        "READY_FOR_TESTNET_REVIEW",
        "BLOCKED_BY_SAFETY_RULE",
        "PLACEHOLDER_ONLY",
    }
    assert plan_body["target"]["network"] == "KEETA_TESTNET_PLACEHOLDER"

    manifest = client.get("/proof/keeta-set-info-submit-plan/manifest")
    assert manifest.status_code == 200
    manifest_body = manifest.json()
    assert manifest_body["schema_version"] == "agent_arena.keeta_set_info_submit_plan_manifest.v1"
    assert manifest_body["submit_plan_hash"].startswith("sha256:")
