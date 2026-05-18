from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from agent_arena.api.agent_registration_api import (
    configure_demo_account_execution_ledger,
    configure_registration_demo_account_execution_adapter,
    reset_registration_demo_store,
)
from agent_arena.api.app import app


def setup_function() -> None:
    reset_registration_demo_store()


def test_demo_account_execution_ledger_endpoints(tmp_path: Path) -> None:
    execution_manifest_path = tmp_path / "exec_manifest.json"
    ledger_path = tmp_path / "demo_exec_ledger.jsonl"
    ledger_manifest_path = tmp_path / "demo_exec_ledger_manifest.json"
    configure_registration_demo_account_execution_adapter(manifest_path=execution_manifest_path)
    configure_demo_account_execution_ledger(enabled=True, ledger_path=ledger_path, manifest_path=ledger_manifest_path)

    client = TestClient(app)
    submitted = client.post(
        "/registration/decisions",
        json={
            "schema_version": "agent_arena.agent_decision_submission_request.v1",
            "agent_id": "agent_hermes_demo",
            "arena_type": "DEMO_ACCOUNT_ARENA_V2",
            "enrollment_id": "enr_0002",
            "decision_id": "api_exec_ledger_open_001",
            "decision_timestamp": "2026-05-08T21:00:00Z",
            "decision_payload": {"action": "OPEN_LONG"},
            "protocol_version": "v1",
            "demo_session_ref": "demo_session_api_exec_ledger_v1",
        },
    )
    record = submitted.json()["record"]
    routed = client.post(
        "/registration/decision-execution-router/dry-run",
        json={"submission_record": record, "mode": "DRY_RUN", "metadata": {"api_test": True}},
    )
    route_result = routed.json()
    executed = client.post(
        "/registration/demo-account-execution/local-simulation",
        json={
            "schema_version": "agent_arena.demo_account_execution_request.v1",
            "mode": "LOCAL_SIMULATION",
            "submission_record": record,
            "route_result": route_result,
            "execution_payload": {"action": "OPEN_LONG", "quantity": "10", "market": "BTCUSDT"},
            "market_prices": {"BTCUSDT": "100"},
            "requested_at": "2026-05-08T21:00:05Z",
            "metadata": {"api_test": True},
        },
    )
    assert executed.status_code == 200

    ledger = client.get("/registration/demo-account-execution-ledger")
    assert ledger.status_code == 200
    payload = ledger.json()
    assert payload["count"] == 1
    assert payload["entries"][0]["execution_status"] == "EXECUTED_LOCAL_SIMULATION"

    manifest = client.get("/registration/demo-account-execution-ledger/manifest")
    assert manifest.status_code == 200
    manifest_payload = manifest.json()
    assert manifest_payload["entry_count"] == 1
    assert manifest_payload["chain_ok"] is True
