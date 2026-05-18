from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import agent_arena.api.routes as routes
import agent_arena.proof.keeta_testnet_manual_submit_executor as manual_submit_executor
import scripts.run_keeta_testnet_submit as legacy_direct_submit_cli
from agent_arena.api.app import app


def test_api_keeta_submit_endpoints_are_removed() -> None:
    client = TestClient(app)
    submit_resp = client.post("/keeta/submit/testnet")
    latest_resp = client.get("/keeta/submit/testnet/latest")
    assert submit_resp.status_code == 404
    assert latest_resp.status_code == 404

    paths = {route.path for route in app.router.routes}
    assert "/keeta/submit/testnet" not in paths
    assert "/keeta/submit/testnet/latest" not in paths


def test_manual_submit_proof_endpoints_do_not_invoke_submit(monkeypatch) -> None:
    called = False

    def _fail_if_called() -> dict[str, object]:
        nonlocal called
        called = True
        raise AssertionError("manual submit executor attempted submit logic unexpectedly")

    monkeypatch.setattr(manual_submit_executor, "run_keeta_testnet_submit", _fail_if_called)

    client = TestClient(app)
    status = client.get("/proof/keeta-testnet-manual-submit-executor/status")
    manifest = client.get("/proof/keeta-testnet-manual-submit-executor/manifest")

    assert status.status_code == 200
    assert manifest.status_code == 200
    assert called is False


def test_api_keeta_sdk_introspection_latest_returns_artifact(monkeypatch, tmp_path) -> None:
    client = TestClient(app)
    artifact = tmp_path / "keeta_sdk_introspection_v1.json"
    artifact.write_text(
        json.dumps(
            {
                "schema_version": "agent_arena.keeta_sdk_introspection.v1",
                "status": "INTROSPECTION_OK",
                "sdk_package": "@keetanetwork/keetanet-client",
                "sdk_version": "0.16.2",
                "top_level_keys": ["UserClient", "lib"],
                "user_client_prototype_keys": ["send", "setInfo", "initBuilder", "publishBuilder"],
                "supports_send_transaction_pattern": True,
                "supports_metadata_set_info": True,
                "supports_generic_anchor_method": True,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(routes, "KEETA_SDK_INTROSPECTION_PATH", artifact)
    resp = client.get("/keeta/sdk/introspection/latest")
    assert resp.status_code == 200
    assert resp.json()["sdk_package"] == "@keetanetwork/keetanet-client"


def test_dashboard_includes_keeta_submit_preview() -> None:
    client = TestClient(app)
    state = client.get("/dashboard/state")
    assert state.status_code == 200
    preview = state.json()["keeta_anchor_preview"]
    assert "sdk_introspection_status" in preview
    assert "testnet_submit_status" in preview
    assert "submit_mode" in preview


def test_legacy_direct_submit_bin_wrapper_removed() -> None:
    root = Path(__file__).resolve().parents[1]
    legacy_wrapper = root / "bin" / "agent-arena-run-keeta-testnet-submit"
    assert legacy_wrapper.exists() is False


def test_legacy_direct_submit_script_is_hard_disabled() -> None:
    assert legacy_direct_submit_cli.LEGACY_DIRECT_SUBMIT_DISABLED is True
    with pytest.raises(SystemExit, match="disabled"):
        legacy_direct_submit_cli.main()
