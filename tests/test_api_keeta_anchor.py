from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_build_and_read_keeta_anchor_event() -> None:
    client = TestClient(app)
    build = client.post("/keeta/build-anchor-event")
    assert build.status_code == 200
    payload = build.json()
    assert payload["status"] == "OK"

    latest = client.get("/keeta/anchor-event/latest")
    assert latest.status_code == 200
    anchor = latest.json()
    assert anchor["tx_status"] == "NOT_SUBMITTED"
    assert str(anchor["payload_hash"]).startswith("sha256:")


def test_dashboard_includes_keeta_anchor_preview() -> None:
    client = TestClient(app)
    client.post("/keeta/build-anchor-event")
    state = client.get("/dashboard/state")
    assert state.status_code == 200
    payload = state.json()
    assert "keeta_anchor_preview" in payload
    assert payload["keeta_anchor_preview"]["tx_status"] == "NOT_SUBMITTED"

