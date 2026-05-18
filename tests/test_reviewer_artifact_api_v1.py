from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import create_app


def _client() -> TestClient:
    return TestClient(create_app())


def test_health_status_version_are_safe() -> None:
    client = _client()
    for path in ("/health", "/status", "/version"):
        response = client.get(path)
        assert response.status_code == 200
        payload = response.json()
        assert payload["service"] == "ANVIANTA"
        serialized = str(payload).lower()
        assert "private_key" not in serialized
        assert "mnemonic" not in serialized
        assert "password" not in serialized


def test_reviewer_status_is_conservative() -> None:
    response = _client().get("/reviewer/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "ANVIANTA"
    assert payload["explorer_confirmed"] is False
    assert "public_reviewer_hub_url" in payload
    assert any("Explorer confirmation pending" in item for item in payload["limitations"])


def test_reviewer_artifact_endpoints_return_sanitized_json() -> None:
    client = _client()
    paths = [
        "/reviewer/release-summary",
        "/reviewer/evidence-pack",
        "/reviewer/keeta-receipt",
        "/reviewer/keeta-report",
        "/reviewer/leaderboard-confidence",
        "/reviewer/overview",
    ]
    for path in paths:
        response = client.get(path)
        assert response.status_code == 200
        payload = response.json()
        assert payload.get("schema_version")
        serialized = str(payload).lower()
        assert "private_key" not in serialized
        assert "mnemonic" not in serialized
        assert "password" not in serialized


def test_keeta_receipt_endpoint_exposes_required_review_fields() -> None:
    response = _client().get("/reviewer/keeta-receipt")
    assert response.status_code == 200
    summary = response.json()["summary"]
    assert "verification_result" in summary
    assert "confidence" in summary
    assert "payload_hash" in summary
    assert "set_info_block_hash" in summary
    assert summary["explorer_confirmed"] is False
    if summary["verification_result"] == "PASS":
        assert summary["claim"] == "SDK-state payload-hash confirmed on Keeta testnet"
        assert summary["limitation"] == "Explorer confirmation pending"
