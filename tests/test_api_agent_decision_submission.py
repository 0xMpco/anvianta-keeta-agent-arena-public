from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from agent_arena.api.agent_registration_api import reset_registration_demo_store
from agent_arena.api.app import app
from agent_arena.identity.ed25519_keys import generate_ed25519_keypair
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.identity.signing import sign_decision_payload


def setup_function() -> None:
    reset_registration_demo_store()


def test_registration_decision_submission_endpoint_accepts_valid_signal() -> None:
    client = TestClient(app)
    resp = client.post(
        "/registration/decisions",
        json={
            "schema_version": "agent_arena.agent_decision_submission_request.v1",
            "agent_id": "agent_openclaw_demo",
            "arena_type": "SIGNAL_ARENA_V1",
            "enrollment_id": "enr_0001",
            "decision_id": "api_dec_signal_ok",
            "decision_timestamp": "2026-05-08T13:00:00Z",
            "decision_payload": {"action": "BUY", "confidence": 0.75},
            "protocol_version": "v1",
            "demo_session_ref": "demo_session_agent_openclaw_demo_v1",
        },
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["accepted"] is True
    assert payload["status"] == "ACCEPTED"


def test_registration_decision_submission_endpoint_rejects_bad_action() -> None:
    client = TestClient(app)
    resp = client.post(
        "/registration/decisions",
        json={
            "schema_version": "agent_arena.agent_decision_submission_request.v1",
            "agent_id": "agent_openclaw_demo",
            "arena_type": "SIGNAL_ARENA_V1",
            "enrollment_id": "enr_0001",
            "decision_id": "api_dec_signal_bad_action",
            "decision_timestamp": "2026-05-08T13:00:01Z",
            "decision_payload": {"action": "OPEN_LONG"},
            "protocol_version": "v1",
            "demo_session_ref": "demo_session_agent_openclaw_demo_v1",
        },
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["accepted"] is False
    assert any(err["code"] == "UNSUPPORTED_ACTION" for err in payload["validation_errors"])


def test_registration_decision_submission_list_endpoint() -> None:
    client = TestClient(app)
    client.post(
        "/registration/decisions",
        json={
            "schema_version": "agent_arena.agent_decision_submission_request.v1",
            "agent_id": "agent_openclaw_demo",
            "arena_type": "SIGNAL_ARENA_V1",
            "enrollment_id": "enr_0001",
            "decision_id": "api_dec_signal_list_001",
            "decision_timestamp": "2026-05-08T13:00:02Z",
            "decision_payload": {"action": "BUY"},
            "protocol_version": "v1",
            "demo_session_ref": "demo_session_agent_openclaw_demo_v1",
        },
    )
    listing = client.get("/registration/decisions")
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["count"] >= 1
    assert isinstance(payload["decisions"], list)


def _signed_decision_payload(*, private_key: str, public_key_id: str, action: str = "BUY") -> dict[str, object]:
    payload: dict[str, object] = {
        "schema_version": "agent_arena.agent_decision.v1",
        "agent_id": "agent_openclaw_demo",
        "context_id": "ctx_1234567890abcdef",
        "action": action,
        "confidence": 0.8,
        "target_exposure": 0.25,
        "reasoning": "Signed external submission for restricted intake.",
        "feature_refs_used": ["canonical_trend_label"],
        "created_at": datetime(2026, 5, 8, 13, 0, 0, tzinfo=UTC).isoformat().replace("+00:00", "Z"),
    }
    payload.update(sign_decision_payload(decision_payload=payload, private_key_b64=private_key, public_key_id=public_key_id))
    return payload


def _decision_request_payload(decision_payload: dict[str, object]) -> dict[str, object]:
    return {
        "schema_version": "agent_arena.agent_decision_submission_request.v1",
        "agent_id": "agent_openclaw_demo",
        "arena_type": "SIGNAL_ARENA_V1",
        "enrollment_id": "enr_0001",
        "decision_id": "api_decision_trust_mode",
        "decision_timestamp": "2026-05-08T13:00:00Z",
        "decision_payload": decision_payload,
        "protocol_version": "v1",
        "demo_session_ref": "demo_session_agent_openclaw_demo_v1",
    }


def test_registration_decision_submission_restricted_mode_rejects_unsigned(monkeypatch, tmp_path) -> None:
    registry_path = tmp_path / "registry.json"
    _ = PublicKeyRegistry(registry_path)
    monkeypatch.setenv("AGENT_ARENA_REGISTRATION_DECISION_TRUST_MODE", "restricted")
    monkeypatch.setenv("AGENT_ARENA_PUBLIC_KEY_REGISTRY_PATH", str(registry_path))
    reset_registration_demo_store()
    client = TestClient(app)
    resp = client.post("/registration/decisions", json=_decision_request_payload({"action": "BUY", "signing_algorithm": "LEGACY_UNSIGNED_DEMO_ONLY"}))
    assert resp.status_code == 200
    body = resp.json()
    assert body["accepted"] is False
    assert any(err["code"] == "UNSIGNED_EXTERNAL_DECISION" for err in body["validation_errors"])


def test_registration_decision_submission_restricted_mode_accepts_valid_signed(monkeypatch, tmp_path) -> None:
    keys = generate_ed25519_keypair()
    registry_path = tmp_path / "registry.json"
    registry = PublicKeyRegistry(registry_path)
    registry.register(agent_id="agent_openclaw_demo", public_key_id="pk-api-1", public_key=keys["public_key"])
    monkeypatch.setenv("AGENT_ARENA_REGISTRATION_DECISION_TRUST_MODE", "restricted")
    monkeypatch.setenv("AGENT_ARENA_PUBLIC_KEY_REGISTRY_PATH", str(registry_path))
    reset_registration_demo_store()
    client = TestClient(app)
    resp = client.post("/registration/decisions", json=_decision_request_payload(_signed_decision_payload(private_key=keys["private_key"], public_key_id="pk-api-1")))
    assert resp.status_code == 200
    body = resp.json()
    assert body["accepted"] is True


def test_registration_decision_submission_restricted_mode_rejects_bad_signature(monkeypatch, tmp_path) -> None:
    keys = generate_ed25519_keypair()
    registry_path = tmp_path / "registry.json"
    registry = PublicKeyRegistry(registry_path)
    registry.register(agent_id="agent_openclaw_demo", public_key_id="pk-api-1", public_key=keys["public_key"])
    signed = _signed_decision_payload(private_key=keys["private_key"], public_key_id="pk-api-1")
    signed["signature"] = "bad-not-b64***"
    monkeypatch.setenv("AGENT_ARENA_REGISTRATION_DECISION_TRUST_MODE", "restricted")
    monkeypatch.setenv("AGENT_ARENA_PUBLIC_KEY_REGISTRY_PATH", str(registry_path))
    reset_registration_demo_store()
    client = TestClient(app)
    resp = client.post("/registration/decisions", json=_decision_request_payload(signed))
    assert resp.status_code == 200
    body = resp.json()
    assert body["accepted"] is False
    assert any(err["code"] == "MALFORMED_SIGNATURE" for err in body["validation_errors"])


def test_registration_decision_submission_restricted_mode_rejects_revoked_key(monkeypatch, tmp_path) -> None:
    keys = generate_ed25519_keypair()
    registry_path = tmp_path / "registry.json"
    registry = PublicKeyRegistry(registry_path)
    registry.register(agent_id="agent_openclaw_demo", public_key_id="pk-api-1", public_key=keys["public_key"])
    registry.revoke(public_key_id="pk-api-1")
    monkeypatch.setenv("AGENT_ARENA_REGISTRATION_DECISION_TRUST_MODE", "restricted")
    monkeypatch.setenv("AGENT_ARENA_PUBLIC_KEY_REGISTRY_PATH", str(registry_path))
    reset_registration_demo_store()
    client = TestClient(app)
    resp = client.post(
        "/registration/decisions",
        json=_decision_request_payload(_signed_decision_payload(private_key=keys["private_key"], public_key_id="pk-api-1")),
    )
    body = resp.json()
    assert body["accepted"] is False
    assert any(err["code"] == "KEY_STATUS_REVOKED" for err in body["validation_errors"])


def test_registration_decision_submission_demo_mode_allows_unsigned(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("AGENT_ARENA_REGISTRATION_DECISION_TRUST_MODE", "demo")
    monkeypatch.setenv("AGENT_ARENA_PUBLIC_KEY_REGISTRY_PATH", str(tmp_path / "registry.json"))
    reset_registration_demo_store()
    client = TestClient(app)
    resp = client.post("/registration/decisions", json=_decision_request_payload({"action": "BUY", "signing_algorithm": "LEGACY_UNSIGNED_DEMO_ONLY"}))
    body = resp.json()
    assert body["accepted"] is True
