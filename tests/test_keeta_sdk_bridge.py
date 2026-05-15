from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_arena.keeta.sdk_bridge import (
    run_keeta_bridge_dry_run,
    validate_keeta_bridge_dry_run_artifact,
)


def test_keeta_sdk_bridge_missing_folder_fails_cleanly(tmp_path: Path) -> None:
    missing = tmp_path / "missing_bridge"
    with pytest.raises(RuntimeError, match="bridge folder"):
        run_keeta_bridge_dry_run(bridge_dir=missing, runtime_dir=tmp_path / "runtime")


def test_keeta_sdk_bridge_missing_node_modules_fails_cleanly(tmp_path: Path) -> None:
    bridge_dir = tmp_path / "keeta_bridge"
    runtime_dir = tmp_path / "runtime" / "keeta"
    (bridge_dir / "src").mkdir(parents=True, exist_ok=True)
    (bridge_dir / "package.json").write_text('{"name":"tmp"}\n', encoding="utf-8")
    (bridge_dir / "src" / "dry_run.ts").write_text("console.log('ok')\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="npm install"):
        run_keeta_bridge_dry_run(bridge_dir=bridge_dir, runtime_dir=runtime_dir)


def test_keeta_sdk_bridge_artifact_validator_accepts_valid_fixture() -> None:
    fixture = {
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
    out = validate_keeta_bridge_dry_run_artifact(json.loads(json.dumps(fixture)))
    assert out["status"] == "DRY_RUN_OK"
