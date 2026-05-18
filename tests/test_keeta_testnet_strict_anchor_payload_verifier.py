"""Local-only tests for the Keeta strict anchor payload verifier.

These exercise the importable ``verify_metadata_base64()`` helper and the
launcher's input gates. They never hit the network and never load the
Node SDK.
"""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "keeta_testnet_strict_anchor_payload_verifier.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "keeta_testnet_strict_anchor_payload_verifier", SCRIPT_PATH
    )
    assert spec and spec.loader, "failed to build module spec"
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, module)
    spec.loader.exec_module(module)
    return module


MODULE = _load_module()

# The exact canonical payload submitted in the successful 2026-05-14 setInfo.
CANONICAL_PAYLOAD: dict[str, str] = {
    "project": "ANVIANTA",
    "proof_type": "ARENA_ROUND_PROOF",
    "round_manifest_hash": "sha256:58b8226835e44a4e28c57138ed818e32fceedd8ff9bcdc0aa9a56dd616a6996b",
    "leaderboard_hash": "sha256:972e02ff91e53473b640bfa8e819c41b9c6c60dec44d8fccc60f19cf54085e4c",
    "created_at": "2026-05-14T11:35:21.920Z",
    "mode": "manual_testnet_anchor_experiment",
}


def _canonical_bytes() -> bytes:
    # Matches V8 JSON.stringify(d) for a dict literal with the keys in
    # insertion order: no whitespace separators, default key order.
    return json.dumps(CANONICAL_PAYLOAD, separators=(",", ":")).encode("utf-8")


def _canonical_base64() -> str:
    return base64.b64encode(_canonical_bytes()).decode("ascii")


def test_canonical_hash_matches_recorded() -> None:
    """Sanity-check: Python canonicalization reproduces the recorded hash."""
    computed = hashlib.sha256(_canonical_bytes()).hexdigest()
    assert (
        f"sha256:{computed}"
        == "sha256:b5f6fc67700dc384a3392790dd3e36ca840922a84101da7802d957e38f5d2f9a"
    )


# ---------------------------------------------------------------------------
# verify_metadata_base64
# ---------------------------------------------------------------------------


def test_canonical_metadata_passes_all_checks() -> None:
    result = MODULE.verify_metadata_base64(_canonical_base64())
    assert result.computed_payload_hash == MODULE.DEFAULT_EXPECTED_PAYLOAD_HASH
    assert result.payload_hash_match is True
    assert result.expected_fields_match is True
    assert result.decode_error is None
    assert result.decoded_payload == CANONICAL_PAYLOAD


def test_each_expected_field_individually_matches() -> None:
    result = MODULE.verify_metadata_base64(_canonical_base64())
    actual = {fc.field: (fc.actual, fc.match) for fc in result.expected_field_results}
    assert actual == {
        "project": ("ANVIANTA", True),
        "proof_type": ("ARENA_ROUND_PROOF", True),
        "created_at": ("2026-05-14T11:35:21.920Z", True),
        "mode": ("manual_testnet_anchor_experiment", True),
    }


def test_tampered_metadata_fails_hash_check() -> None:
    tampered = dict(CANONICAL_PAYLOAD)
    tampered["project"] = "EVIL_AGENT"
    bad = base64.b64encode(
        json.dumps(tampered, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    result = MODULE.verify_metadata_base64(bad)
    assert result.payload_hash_match is False
    assert result.computed_payload_hash != MODULE.DEFAULT_EXPECTED_PAYLOAD_HASH
    assert result.expected_fields_match is False
    project_field = next(
        fc for fc in result.expected_field_results if fc.field == "project"
    )
    assert project_field.actual == "EVIL_AGENT"
    assert project_field.match is False


def test_wrong_created_at_breaks_field_match_but_local_hash_changes() -> None:
    tampered = dict(CANONICAL_PAYLOAD)
    tampered["created_at"] = "1999-01-01T00:00:00.000Z"
    bad = base64.b64encode(
        json.dumps(tampered, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    result = MODULE.verify_metadata_base64(bad)
    assert result.payload_hash_match is False
    assert result.expected_fields_match is False


def test_explicit_wrong_expected_hash_fails() -> None:
    wrong_expected = (
        "sha256:0000000000000000000000000000000000000000000000000000000000000000"
    )
    result = MODULE.verify_metadata_base64(
        _canonical_base64(), expected_payload_hash=wrong_expected
    )
    # Computed hash is still the real one, but match flag is False.
    assert result.payload_hash_match is False
    assert result.expected_payload_hash == wrong_expected
    assert (
        result.computed_payload_hash
        == "sha256:b5f6fc67700dc384a3392790dd3e36ca840922a84101da7802d957e38f5d2f9a"
    )


def test_invalid_base64_returns_decode_error() -> None:
    result = MODULE.verify_metadata_base64("not_base64!!!@@@")
    assert result.payload_hash_match is False
    assert result.computed_payload_hash is None
    assert result.decode_error is not None
    assert "base64 decode failed" in result.decode_error


def test_valid_base64_but_not_json_returns_parse_error() -> None:
    not_json = base64.b64encode(b"hello world").decode("ascii")
    result = MODULE.verify_metadata_base64(not_json)
    # Hash check still runs against the raw bytes.
    assert result.payload_hash_match is False
    assert result.computed_payload_hash == (
        "sha256:" + hashlib.sha256(b"hello world").hexdigest()
    )
    assert result.decoded_payload is None
    assert result.decode_error is not None


def test_json_object_with_missing_fields_marks_them_unmatched() -> None:
    minimal = base64.b64encode(b'{"project":"ANVIANTA"}').decode("ascii")
    result = MODULE.verify_metadata_base64(minimal)
    assert result.expected_fields_match is False
    by_field = {fc.field: fc for fc in result.expected_field_results}
    assert by_field["project"].match is True
    assert by_field["proof_type"].match is False
    assert by_field["proof_type"].actual is None


def test_hash_normalization_accepts_uppercase_and_no_prefix() -> None:
    # Same digest, written in different ways — all must compare equal.
    upper = (
        "sha256:B5F6FC67700DC384A3392790DD3E36CA840922A84101DA7802D957E38F5D2F9A"
    )
    no_prefix = (
        "b5f6fc67700dc384a3392790dd3e36ca840922a84101da7802d957e38f5d2f9a"
    )
    for variant in (upper, no_prefix):
        result = MODULE.verify_metadata_base64(
            _canonical_base64(), expected_payload_hash=variant
        )
        assert result.payload_hash_match is True


def test_module_constants_are_what_the_node_verifier_uses() -> None:
    assert (
        MODULE.DEFAULT_ACCOUNT
        == "keeta_aab7zr2jncyh7fdbbu3yszg7552h5lbtf6xa7w4vmm3y2v3cplccdmyujlligry"
    )
    assert (
        MODULE.DEFAULT_EXPECTED_PAYLOAD_HASH
        == "sha256:b5f6fc67700dc384a3392790dd3e36ca840922a84101da7802d957e38f5d2f9a"
    )
    assert (
        MODULE.DEFAULT_EXPECTED_SET_INFO_BLOCK_HASH
        == "56A0D4558C0722A179C3278B8B42765A4542A3358499464171A5D0D07D708CC6"
    )
    assert MODULE.EXPECTED_FIELDS == {
        "project": "ANVIANTA",
        "proof_type": "ARENA_ROUND_PROOF",
        "created_at": "2026-05-14T11:35:21.920Z",
        "mode": "manual_testnet_anchor_experiment",
    }


# ---------------------------------------------------------------------------
# Launcher input gates
# ---------------------------------------------------------------------------


def _set_env(monkeypatch, env: dict[str, str]) -> None:
    for k in (
        "ANVIANTA_KEETA_TESTNET_NETWORK",
        "ANVIANTA_KEETA_TESTNET_ACCOUNT",
        "ANVIANTA_KEETA_EXPECTED_PAYLOAD_HASH",
        "ANVIANTA_KEETA_EXPECTED_SET_INFO_BLOCK_HASH",
    ):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)


def test_launcher_refuses_when_network_missing(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, {})
    rc = MODULE.main(["--dry-check"])
    assert rc == 2
    assert "ANVIANTA_KEETA_TESTNET_NETWORK" in capsys.readouterr().err


def test_launcher_refuses_when_network_wrong(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, {"ANVIANTA_KEETA_TESTNET_NETWORK": "main"})
    rc = MODULE.main(["--dry-check"])
    assert rc == 2
    assert "ANVIANTA_KEETA_TESTNET_NETWORK" in capsys.readouterr().err


def test_launcher_dry_check_accepts_valid_input(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, {"ANVIANTA_KEETA_TESTNET_NETWORK": "test"})
    rc = MODULE.main(["--dry-check"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Strict verifier" in out
    assert "Dry-check OK" in out


def test_launcher_refuses_bad_account(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, {"ANVIANTA_KEETA_TESTNET_NETWORK": "test"})
    rc = MODULE.main(["--dry-check", "--account", "not-an-account"])
    assert rc == 2
    assert "Account address" in capsys.readouterr().err


def test_launcher_refuses_bad_payload_hash(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, {"ANVIANTA_KEETA_TESTNET_NETWORK": "test"})
    rc = MODULE.main(
        ["--dry-check", "--expected-payload-hash", "not-a-hash"]
    )
    assert rc == 2
    assert "payload hash" in capsys.readouterr().err.lower()


def test_launcher_refuses_bad_block_hash(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, {"ANVIANTA_KEETA_TESTNET_NETWORK": "test"})
    rc = MODULE.main(["--dry-check", "--expected-block-hash", "abc"])
    assert rc == 2
    assert "block hash" in capsys.readouterr().err.lower()


def test_launcher_refuses_bad_timeout(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, {"ANVIANTA_KEETA_TESTNET_NETWORK": "test"})
    rc = MODULE.main(["--dry-check", "--timeout-ms", "0"])
    assert rc == 2
    assert "timeout" in capsys.readouterr().err.lower()


def test_launcher_dry_check_does_not_leak_anything_secret(
    monkeypatch, capsys
) -> None:
    # Sanity: dry-check output contains expected public values only.
    _set_env(monkeypatch, {"ANVIANTA_KEETA_TESTNET_NETWORK": "test"})
    rc = MODULE.main(["--dry-check"])
    assert rc == 0
    captured = capsys.readouterr()
    combined = captured.out + captured.err
    for forbidden in ("seed", "private", "secret", "passphrase", "mnemonic"):
        assert forbidden not in combined.lower()
