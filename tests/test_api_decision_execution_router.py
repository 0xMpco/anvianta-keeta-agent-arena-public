from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from agent_arena.api.agent_registration_api import (
    configure_registration_decision_execution_router,
    reset_registration_demo_store,
)
from agent_arena.api.app import app


def setup_function() -> None:
    reset_registration_demo_store()


def test_decision_execution_router_dry_run_endpoint(tmp_path: Path) -> None:
    manifest_path = tmp_path / "decision_execution_router_manifest.json"
    configure_registration_decision_execution_router(manifest_path=manifest_path)
    client = TestClient(app)

    submitted = client.post(
        "/registration/decisions",
        json={
            "schema_version": "agent_arena.agent_decision_submission_request.v1",
            "agent_id": "agent_openclaw_demo",
            "arena_type": "SIGNAL_ARENA_V1",
            "enrollment_id": "enr_0001",
            "decision_id": "api_router_dry_run_001",
            "decision_timestamp": "2026-05-08T17:00:00Z",
            "decision_payload": {"action": "BUY"},
            "protocol_version": "v1",
            "demo_session_ref": "demo_session_api_router_v1",
        },
    )
    assert submitted.status_code == 200
    record = submitted.json()["record"]

    routed = client.post(
        "/registration/decision-execution-router/dry-run",
        json={
            "submission_record": record,
            "mode": "DRY_RUN",
            "metadata": {"api_test": True},
        },
    )
    assert routed.status_code == 200
    payload = routed.json()
    assert payload["mode"] == "DRY_RUN"
    assert payload["route_status"] == "ROUTABLE"
    assert payload["routable"] is True
    assert payload["dry_run_plan"]["mutation_allowed"] is False
    assert payload["dry_run_plan"]["no_arena_state_mutation"] is True

    manifest = client.get("/registration/decision-execution-router/manifest")
    assert manifest.status_code == 200
    manifest_payload = manifest.json()
    assert manifest_payload["total_records"] == 1
    assert manifest_payload["routable_count"] == 1
    assert manifest_payload["dry_run_only"] is True
