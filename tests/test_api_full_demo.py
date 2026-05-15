from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import app


def test_api_run_and_fetch_full_demo_result() -> None:
    client = TestClient(app)

    run = client.post("/demo/run-full-demo", json={"rows": 20, "decision_rows": 20, "start_index": 0, "symbol": "BTCUSDT"})
    assert run.status_code == 200
    run_payload = run.json()
    assert run_payload["status"] == "OK"
    assert run_payload["manifest_chain_status"] == "PASS"

    latest = client.get("/demo/full-demo-result/latest")
    assert latest.status_code == 200
    payload = latest.json()
    assert payload["status"] == "OK"
    assert payload["schema_version"] == "agent_arena.full_demo_result.v1"
    assert payload["summary"]["api_endpoint_path"] == "/demo/full-demo-result/latest"
    assert payload["summary"]["manifest_chain_status"] == "PASS"
    assert payload["safety_guards"]["no_live_trading"] is True
    assert payload["safety_guards"]["no_blockchain_write"] is True
    assert payload["safety_guards"]["no_wallet_or_private_keys"] is True
    assert payload["disclaimers"] == [
        "no live trading",
        "no blockchain write",
        "no token launch",
        "local prototype only",
    ]
