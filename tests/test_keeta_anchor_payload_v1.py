from __future__ import annotations

import json
from pathlib import Path

import pytest

import scripts.build_keeta_anchor_payload as builder
from scripts.submit_keeta_anchor_payload import validate_submit_gates, _sanitize_text
from scripts.verify_latest_keeta_anchor_payload import validate_receipt_payload


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")


def test_anchor_payload_hash_is_deterministic(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(builder, "ROOT", tmp_path)
    _write_json(tmp_path / "runtime/evidence_packs/latest/evidence_pack_manifest.json", {"a": 1})
    _write_json(tmp_path / "runtime/trust/public_root_hash_mirror_latest.json", {"b": 2})
    _write_json(tmp_path / "runtime/dashboard/leaderboard_split_latest.json", {"c": 3})
    _write_json(tmp_path / "runtime/trust/release_profile_trust_gate_summary_latest.json", {"d": 4})

    p1 = builder.build_payload(created_at=builder.datetime(2026, 5, 14, tzinfo=builder.UTC))
    p2 = builder.build_payload(created_at=builder.datetime(2026, 5, 14, tzinfo=builder.UTC))
    assert p1.aggregate_artifact_hash == p2.aggregate_artifact_hash


def test_anchor_payload_missing_required_raises(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(builder, "ROOT", tmp_path)
    with pytest.raises(FileNotFoundError):
        builder.build_payload()


def test_anchor_payload_writes_json_and_sha(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(builder, "ROOT", tmp_path)
    _write_json(tmp_path / "runtime/evidence_packs/latest/evidence_pack_manifest.json", {"a": 1})
    _write_json(tmp_path / "runtime/trust/public_root_hash_mirror_latest.json", {"b": 2})
    _write_json(tmp_path / "runtime/dashboard/leaderboard_split_latest.json", {"c": 3})
    _write_json(tmp_path / "runtime/trust/release_profile_trust_gate_summary_latest.json", {"d": 4})

    payload = builder.build_payload(created_at=builder.datetime(2026, 5, 14, tzinfo=builder.UTC))
    out_json = tmp_path / "runtime/keeta/anchor_payload_latest.json"
    out_sha = tmp_path / "runtime/keeta/anchor_payload_latest.sha256"
    result = builder.write_payload(payload, output_json=out_json, output_sha256=out_sha)

    assert out_json.exists()
    assert out_sha.exists()
    assert result["payload_hash"].startswith("sha256:")


def test_submit_runner_refuses_without_gates(monkeypatch: pytest.MonkeyPatch) -> None:
    env = {
        "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED": "0",
        "ANVIANTA_KEETA_TESTNET_NETWORK": "main",
        "ANVIANTA_KEETA_SEED": "deadbeef",
        "ANVIANTA_KEETA_MANUAL_CONFIRM": "no",
    }
    ok, errors = validate_submit_gates(env)
    assert ok is False
    assert len(errors) >= 3


def test_seed_not_leaked_in_sanitize(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "a" * 64)
    text = _sanitize_text(f"error with seed {'a'*64}")
    assert "[REDACTED]" in text
    assert ("a" * 64) not in text


def _base_receipt(**overrides) -> dict:
    receipt = {
        "schema_version": "anvianta.keeta_anchor_receipt.v1",
        "project": "ANVIANTA",
        "brand": "ANVIANTA",
        "system": "ANVIANTA Proof Bundle Anchor Pipeline",
        "account": "keeta_test",
        "network": "test",
        "payload_hash": "sha256:" + "1" * 64,
        "expected_payload_hash": "sha256:" + "1" * 64,
        "computed_payload_hash": "sha256:" + "1" * 64,
        "payload_hash_match": True,
        "metadata_found": True,
        "set_info_block_found": True,
        "set_info_block_hash": "ABCD",
        "matching_block_candidates": [],
        "checked_chain_blocks_count": 3,
        "sdk_methods_used": ["Client.getAccountInfo"],
        "verification_result": "PASS",
        "confidence": "sdk_state_payload_hash_confirmed",
        "failure_reasons": [],
        "warnings": [],
        "explorer_confirmed": False,
        "created_at": "2026-05-14T00:00:00Z",
        "source_payload_path": "runtime/keeta/anchor_payload_latest.json",
    }
    receipt.update(overrides)
    return receipt


def test_receipt_validator_accepts_valid_pass_receipt() -> None:
    validate_receipt_payload(_base_receipt())


def test_receipt_validator_rejects_missing_field() -> None:
    with pytest.raises(RuntimeError):
        validate_receipt_payload({"account": "x"})


def test_receipt_validator_rejects_legacy_agent_arena_schema() -> None:
    bad = _base_receipt(schema_version="agent_arena.keeta_anchor_receipt.v1")
    with pytest.raises(RuntimeError, match="schema_version"):
        validate_receipt_payload(bad)


def test_receipt_validator_requires_anvianta_project_branding() -> None:
    bad = _base_receipt(project="agent_arena")
    with pytest.raises(RuntimeError, match="ANVIANTA"):
        validate_receipt_payload(bad)


def test_fail_can_never_be_payload_hash_confirmed() -> None:
    # This is exactly the KROK 224 inconsistency that must be impossible now.
    bad = _base_receipt(
        verification_result="FAIL",
        confidence="sdk_state_payload_hash_confirmed",
        payload_hash_match=True,
        set_info_block_found=False,
    )
    with pytest.raises(RuntimeError, match="FAIL must NEVER"):
        validate_receipt_payload(bad)


def test_payload_hash_match_without_block_must_be_warn() -> None:
    # Matching metadata but missing block hash -> WARN, never PASS.
    bad_pass = _base_receipt(
        verification_result="PASS",
        confidence="sdk_state_payload_hash_confirmed",
        payload_hash_match=True,
        set_info_block_found=False,
        set_info_block_hash=None,
    )
    with pytest.raises(RuntimeError, match="PASS requires"):
        validate_receipt_payload(bad_pass)

    good_warn = _base_receipt(
        verification_result="WARN",
        confidence="sdk_state_metadata_confirmed_block_missing",
        payload_hash_match=True,
        set_info_block_found=False,
        set_info_block_hash=None,
    )
    validate_receipt_payload(good_warn)


def test_payload_hash_mismatch_must_be_fail() -> None:
    good_fail = _base_receipt(
        verification_result="FAIL",
        confidence="sdk_state_verification_failed",
        payload_hash_match=False,
        set_info_block_found=False,
        set_info_block_hash=None,
        computed_payload_hash="sha256:" + "2" * 64,
    )
    validate_receipt_payload(good_fail)

    # A mismatch may not be reported as PASS/WARN.
    bad = _base_receipt(
        verification_result="WARN",
        confidence="sdk_state_metadata_confirmed_block_missing",
        payload_hash_match=False,
    )
    with pytest.raises(RuntimeError):
        validate_receipt_payload(bad)


def test_pass_requires_both_match_and_block() -> None:
    validate_receipt_payload(
        _base_receipt(
            verification_result="PASS",
            confidence="sdk_state_payload_hash_confirmed",
            payload_hash_match=True,
            set_info_block_found=True,
            set_info_block_hash="DEADBEEF",
        )
    )


def test_receipt_validator_rejects_unknown_confidence() -> None:
    with pytest.raises(RuntimeError, match="confidence"):
        validate_receipt_payload(_base_receipt(confidence="totally_made_up"))
