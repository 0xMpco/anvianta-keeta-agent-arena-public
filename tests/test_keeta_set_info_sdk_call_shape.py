from __future__ import annotations

import json
import socket
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.proof.keeta_set_info_sdk_call_shape import (
    build_keeta_set_info_call_shape_manifest,
    discover_keeta_set_info_call_shape,
    export_keeta_set_info_call_shape,
    validate_keeta_set_info_call_shape,
)


def test_verifier_returns_structured_status() -> None:
    call_shape = discover_keeta_set_info_call_shape(
        generated_at=datetime(2026, 5, 9, 0, 10, 0, tzinfo=UTC),
    )
    assert call_shape.schema_version == "agent_arena.keeta_set_info_sdk_call_shape.v1"
    assert call_shape.status.schema_version == "agent_arena.keeta_set_info_sdk_call_shape_status.v1"
    assert call_shape.status.status in {
        "VERIFIED",
        "PARTIALLY_VERIFIED",
        "NOT_FOUND",
        "AMBIGUOUS",
        "PLACEHOLDER_ONLY",
        "BLOCKED",
    }


def test_verifier_records_findings_and_unknowns() -> None:
    call_shape = discover_keeta_set_info_call_shape()
    assert len(call_shape.findings) > 0
    assert isinstance(call_shape.unknowns, list)
    assert call_shape.future_call_preview_metadata_only.get("non_executable") is True


def test_no_network_calls_are_performed(monkeypatch) -> None:
    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in local call-shape verifier")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    call_shape = discover_keeta_set_info_call_shape()
    assert call_shape.no_network_call_performed is True


def test_no_private_keys_or_secrets_in_exported_artifacts(tmp_path: Path) -> None:
    call_shape = discover_keeta_set_info_call_shape()
    built = export_keeta_set_info_call_shape(
        call_shape=call_shape,
        call_shape_path=tmp_path / "keeta_set_info_sdk_call_shape.json",
        manifest_path=tmp_path / "keeta_set_info_sdk_call_shape_manifest.json",
    )
    serialized = json.dumps(
        {
            "call_shape": built.call_shape.model_dump(mode="json"),
            "manifest": built.manifest.model_dump(mode="json"),
        }
    ).lower()
    assert "anvianta_keeta_seed" not in serialized
    assert "sensitive_seed_value" not in serialized
    assert '"private_key":' not in serialized


def test_call_shape_hash_is_deterministic() -> None:
    ts = datetime(2026, 5, 9, 0, 11, 0, tzinfo=UTC)
    a = discover_keeta_set_info_call_shape(generated_at=ts)
    b = discover_keeta_set_info_call_shape(generated_at=ts)
    assert a.call_shape_hash == b.call_shape_hash


def test_manifest_hash_is_deterministic(tmp_path: Path) -> None:
    ts = datetime(2026, 5, 9, 0, 12, 0, tzinfo=UTC)
    call_shape = discover_keeta_set_info_call_shape(generated_at=ts)
    validation = validate_keeta_set_info_call_shape(call_shape=call_shape)
    a = build_keeta_set_info_call_shape_manifest(
        call_shape=call_shape,
        validation=validation,
        call_shape_path=tmp_path / "keeta_set_info_sdk_call_shape.json",
        generated_at=ts,
    )
    b = build_keeta_set_info_call_shape_manifest(
        call_shape=call_shape,
        validation=validation,
        call_shape_path=tmp_path / "keeta_set_info_sdk_call_shape.json",
        generated_at=ts,
    )
    assert a.manifest_hash == b.manifest_hash
