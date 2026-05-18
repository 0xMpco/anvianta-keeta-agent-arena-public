from __future__ import annotations

import json

import pytest

from agent_arena.keeta.sdk_bridge import (
    run_keeta_testnet_submit,
    validate_keeta_testnet_submit_artifact,
)


def test_keeta_testnet_submit_requires_env_guards() -> None:
    with pytest.raises(RuntimeError, match="ANVIANTA_KEETA_ENABLE_SUBMIT"):
        run_keeta_testnet_submit()


def test_keeta_submit_validator_rejects_seed_leak_marker() -> None:
    payload = {
        "schema_version": "agent_arena.keeta_testnet_submit_result.v1",
        "status": "SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING",
        "submit_status": "SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING",
        "network": "test",
        "mode": "pending",
        "signer_public_key": "keeta_abc",
        "anchor_payload_hash": "sha256:abc",
        "round_manifest_hash": "sha256:def",
        "notes": ["ok"],
        "raw_response_sanitized": {"ANVIANTA_KEETA_SEED": "leak"},
    }
    with pytest.raises(RuntimeError, match="seed/private key marker"):
        validate_keeta_testnet_submit_artifact(json.loads(json.dumps(payload)))


def test_keeta_submit_validator_accepts_safe_fixture() -> None:
    payload = {
        "schema_version": "agent_arena.keeta_testnet_submit_result.v1",
        "status": "SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING",
        "submit_status": "SUBMIT_NOT_IMPLEMENTED_SDK_METHOD_PENDING",
        "network": "test",
        "mode": "pending",
        "signer_public_key": "keeta_abc",
        "anchor_payload_hash": "sha256:abc",
        "round_manifest_hash": "sha256:def",
        "notes": ["pending"],
        "raw_response_sanitized": None,
    }
    out = validate_keeta_testnet_submit_artifact(json.loads(json.dumps(payload)))
    assert out["network"] == "test"
