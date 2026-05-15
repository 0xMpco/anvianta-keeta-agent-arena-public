from __future__ import annotations

import json

from fastapi.testclient import TestClient

import agent_arena.api.routes as routes
from agent_arena.api.app import app


def test_api_keeta_bridge_dry_run_returns_clear_error_on_missing_deps(monkeypatch) -> None:
    client = TestClient(app)

    def _boom() -> dict[str, str]:
        raise RuntimeError("Keeta bridge dependencies are not installed. Run npm install first.")

    monkeypatch.setattr(routes, "run_keeta_bridge_dry_run", _boom)
    resp = client.post("/keeta/bridge/dry-run")
    assert resp.status_code == 400
    assert "npm install" in resp.json()["detail"]


def test_api_keeta_bridge_latest_returns_artifact(monkeypatch, tmp_path) -> None:
    client = TestClient(app)
    artifact = tmp_path / "keeta_bridge_dry_run_v1.json"
    artifact.write_text(
        json.dumps(
            {
                "schema_version": "agent_arena.keeta_bridge_dry_run.v1",
                "status": "DRY_RUN_OK",
                "dry_run_status": "DRY_RUN_OK",
                "submit_status": "SUBMISSION_DISABLED_BY_DEFAULT",
                "network": "KEETA",
                "environment": "local_spec",
                "bridge_payload_hash": "sha256:abc",
                "bridge_payload": {
                    "project": "ANVIANTA",
                    "proof_type": "KEETA_PROOF_ANCHOR",
                    "payload_hash": "sha256:abc",
                    "round_manifest_hash": "sha256:def",
                    "created_at": "2026-05-07T00:00:00Z",
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(routes, "KEETA_BRIDGE_DRY_RUN_PATH", artifact)
    resp = client.get("/keeta/bridge/dry-run/latest")
    assert resp.status_code == 200
    assert resp.json()["status"] == "DRY_RUN_OK"


def test_dashboard_includes_keeta_sdk_bridge_preview() -> None:
    client = TestClient(app)
    state = client.get("/dashboard/state")
    assert state.status_code == 200
    payload = state.json()
    assert "keeta_anchor_preview" in payload
    preview = payload["keeta_anchor_preview"]
    assert "bridge_status" in preview
    assert "bridge_payload_hash" in preview
    assert "dry_run_status" in preview
    assert "submit_status" in preview
    assert "submission disabled by default" in preview.get("note", "").lower()
