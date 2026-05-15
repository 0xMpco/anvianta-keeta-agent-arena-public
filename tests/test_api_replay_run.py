from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_replay_run_flow() -> None:
    client = TestClient(app)
    b = client.post("/replay-window/build", json={"rows": 30, "start_index": 0, "symbol": "BTCUSDT"})
    assert b.status_code == 200
    d = client.post("/replay/submit-sample-decisions", json={"rows": 20})
    assert d.status_code == 200
    assert d.json()["status"] == "OK"
    r = client.post("/replay/run-round")
    assert r.status_code == 200
    assert r.json()["status"] == "OK"
    l = client.post("/replay/build-leaderboard")
    assert l.status_code == 200
    s = client.get("/replay/summary")
    assert s.status_code == 200
    summary = s.json()
    assert summary["status"] == "OK"
    assert summary["replay_rows"] >= 20
    assert summary["replay_leaderboard_rows"] >= 1

