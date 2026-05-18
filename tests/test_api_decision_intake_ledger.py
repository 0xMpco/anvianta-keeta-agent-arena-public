from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from agent_arena.api.agent_registration_api import configure_registration_decision_ledger, reset_registration_demo_store
from agent_arena.api.app import app


def setup_function() -> None:
    reset_registration_demo_store()


def _client() -> TestClient:
    return TestClient(app)


def test_registration_decision_ledger_endpoints(tmp_path: Path) -> None:
    ledger_path = tmp_path / "decision_intake_ledger.jsonl"
    manifest_path = tmp_path / "decision_intake_ledger_manifest.json"
    configure_registration_decision_ledger(enabled=True, ledger_path=ledger_path, manifest_path=manifest_path)

    client = _client()
    accepted = client.post(
        "/registration/decisions",
        json={
            "schema_version": "agent_arena.agent_decision_submission_request.v1",
            "agent_id": "agent_openclaw_demo",
            "arena_type": "SIGNAL_ARENA_V1",
            "enrollment_id": "enr_0001",
            "decision_id": "api_ledger_accept_001",
            "decision_timestamp": "2026-05-08T13:00:10Z",
            "decision_payload": {"action": "BUY"},
            "protocol_version": "v1",
            "demo_session_ref": "demo_session_agent_openclaw_demo_v1",
        },
    )
    rejected = client.post(
        "/registration/decisions",
        json={
            "schema_version": "agent_arena.agent_decision_submission_request.v1",
            "agent_id": "agent_openclaw_demo",
            "arena_type": "SIGNAL_ARENA_V1",
            "enrollment_id": "enr_0001",
            "decision_id": "api_ledger_reject_001",
            "decision_timestamp": "2026-05-08T13:00:11Z",
            "decision_payload": {"action": "OPEN_LONG"},
            "protocol_version": "v1",
            "demo_session_ref": "demo_session_agent_openclaw_demo_v1",
        },
    )
    assert accepted.status_code == 200
    assert rejected.status_code == 200

    ledger = client.get("/registration/decision-ledger")
    assert ledger.status_code == 200
    ledger_payload = ledger.json()
    assert ledger_payload["count"] == 2
    assert ledger_payload["entries"][0]["submission_status"] == "ACCEPTED"
    assert ledger_payload["entries"][1]["submission_status"] == "REJECTED"

    manifest = client.get("/registration/decision-ledger/manifest")
    assert manifest.status_code == 200
    manifest_payload = manifest.json()
    assert manifest_payload["entry_count"] == 2
    assert manifest_payload["chain_ok"] is True
    assert manifest_payload["status_counts"]["ACCEPTED"] == 1
    assert manifest_payload["status_counts"]["REJECTED"] == 1
