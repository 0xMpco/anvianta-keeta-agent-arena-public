from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_arena.keeta.sdk_bridge import (
    run_keeta_sdk_introspection,
    validate_keeta_sdk_introspection_artifact,
)


def test_keeta_sdk_introspection_missing_bridge_fails_cleanly(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="bridge folder"):
        run_keeta_sdk_introspection(bridge_dir=tmp_path / "missing_bridge", runtime_dir=tmp_path / "runtime")


def test_keeta_sdk_introspection_missing_node_modules_fails_cleanly(tmp_path: Path) -> None:
    bridge_dir = tmp_path / "keeta_bridge"
    runtime_dir = tmp_path / "runtime" / "keeta"
    (bridge_dir / "src").mkdir(parents=True, exist_ok=True)
    (bridge_dir / "package.json").write_text('{"name":"tmp"}\n', encoding="utf-8")
    (bridge_dir / "src" / "introspect_sdk.ts").write_text("console.log('ok')\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="npm install"):
        run_keeta_sdk_introspection(bridge_dir=bridge_dir, runtime_dir=runtime_dir)


def test_keeta_sdk_introspection_artifact_validator_accepts_valid_fixture() -> None:
    fixture = {
        "schema_version": "agent_arena.keeta_sdk_introspection.v1",
        "status": "INTROSPECTION_OK",
        "sdk_package": "@keetanetwork/keetanet-client",
        "sdk_version": "0.16.2",
        "top_level_keys": ["UserClient", "lib"],
        "user_client_prototype_keys": ["initBuilder", "publishBuilder", "send", "setInfo"],
        "supports_send_transaction_pattern": True,
        "supports_metadata_set_info": True,
        "supports_generic_anchor_method": True,
    }
    out = validate_keeta_sdk_introspection_artifact(json.loads(json.dumps(fixture)))
    assert out["sdk_package"] == "@keetanetwork/keetanet-client"
