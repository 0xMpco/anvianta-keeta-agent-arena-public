from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def _now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def test_valid_decision_accepted() -> None:
    client = TestClient(app)
    latest = client.get("/contexts/latest").json()
    payload = {
        "schema_version": "agent_arena.agent_decision.v1",
        "agent_id": "sdk_no_trade_agent",
        "context_id": latest["context_id"],
        "action": "NO_TRADE",
        "confidence": 0.9,
        "target_exposure": 0.0,
        "reasoning": "API boundary acceptance test.",
        "feature_refs_used": ["mtf_context_quality"],
        "created_at": _now_iso(),
    }
    resp = client.post("/decisions", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ACCEPTED"
    assert str(body["payload_hash"]).startswith("sha256:")


def test_bad_decision_rejected() -> None:
    client = TestClient(app)
    latest = client.get("/contexts/latest").json()
    payload = {
        "schema_version": "agent_arena.agent_decision.v1",
        "agent_id": "sdk_momentum_agent",
        "context_id": latest["context_id"],
        "action": "LONG",
        "confidence": 2.0,
        "target_exposure": 0.2,
        "reasoning": "bad",
        "feature_refs_used": [],
        "created_at": _now_iso(),
        "wallet": "forbidden",
    }
    resp = client.post("/decisions", json=payload)
    assert resp.status_code == 400
    assert "Forbidden decision fields" in resp.json()["detail"] or "Input should" in resp.json()["detail"]

