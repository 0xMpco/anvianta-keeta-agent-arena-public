from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_replay_window_build_and_latest() -> None:
    client = TestClient(app)
    build = client.post("/replay-window/build", json={"rows": 10, "start_index": 0, "symbol": "BTCUSDT"})
    assert build.status_code == 200
    body = build.json()
    assert body["status"] == "OK"
    assert body["row_count_written"] == 10

    latest = client.get("/replay-window/latest")
    assert latest.status_code == 200
    payload = latest.json()
    assert payload["metadata"]["row_count_written"] == 10
    assert payload["row_count"] == 10

