"""Local-only safety tests for the Keeta testnet manual anchor experiment.

These tests cover only the Python launcher's gates and helpers. They never
attempt to load the Node SDK and never hit the network.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "keeta_testnet_manual_anchor_experiment.py"


def _load_module():
    """Import the script as a module without executing main()."""
    spec = importlib.util.spec_from_file_location(
        "keeta_testnet_manual_anchor_experiment", SCRIPT_PATH
    )
    assert spec and spec.loader, "Failed to build module spec"
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(spec.name, module)
    spec.loader.exec_module(module)
    return module


MODULE = _load_module()

VALID_SEED = "0" * 64
VALID_ENV = {
    "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED": "1",
    "ANVIANTA_KEETA_TESTNET_NETWORK": "test",
    "ANVIANTA_KEETA_SEED": VALID_SEED,
    "ANVIANTA_KEETA_MANUAL_CONFIRM": "I_UNDERSTAND_THIS_SUBMITS_TO_KEETA_TESTNET",
}


def _set_env(monkeypatch, env: dict[str, str]) -> None:
    for k in (
        "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED",
        "ANVIANTA_KEETA_TESTNET_NETWORK",
        "ANVIANTA_KEETA_SEED",
        "ANVIANTA_KEETA_MANUAL_CONFIRM",
        "ANVIANTA_KEETA_MANUAL_EXPERIMENT_TIMEOUT_MS",
        "ANVIANTA_KEETA_MANUAL_EXPERIMENT_MODE",
    ):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)


def test_refuses_when_no_env(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, {})
    rc = MODULE.main(["--dry-check"])
    assert rc == 2
    err = capsys.readouterr().err
    assert "Refused" in err
    assert "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED" in err


def test_refuses_when_submit_enabled_wrong_value(monkeypatch, capsys) -> None:
    env = dict(VALID_ENV)
    env["ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED"] = "yes"
    _set_env(monkeypatch, env)
    rc = MODULE.main(["--dry-check"])
    assert rc == 2
    assert "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED" in capsys.readouterr().err


def test_refuses_when_network_wrong(monkeypatch, capsys) -> None:
    env = dict(VALID_ENV)
    env["ANVIANTA_KEETA_TESTNET_NETWORK"] = "main"
    _set_env(monkeypatch, env)
    rc = MODULE.main(["--dry-check"])
    assert rc == 2
    assert "ANVIANTA_KEETA_TESTNET_NETWORK" in capsys.readouterr().err


def test_refuses_when_manual_confirm_wrong(monkeypatch, capsys) -> None:
    env = dict(VALID_ENV)
    env["ANVIANTA_KEETA_MANUAL_CONFIRM"] = "yes please"
    _set_env(monkeypatch, env)
    rc = MODULE.main(["--dry-check"])
    assert rc == 2
    assert "ANVIANTA_KEETA_MANUAL_CONFIRM" in capsys.readouterr().err


@pytest.mark.parametrize(
    "bad_seed",
    [
        "",
        "0x" + "a" * 62,
        "z" * 64,
        "a" * 63,
        "a" * 65,
        "00ff",
    ],
)
def test_refuses_invalid_seed(monkeypatch, capsys, bad_seed: str) -> None:
    env = dict(VALID_ENV)
    env["ANVIANTA_KEETA_SEED"] = bad_seed
    _set_env(monkeypatch, env)
    rc = MODULE.main(["--dry-check"])
    assert rc == 2
    assert "ANVIANTA_KEETA_SEED" in capsys.readouterr().err


def test_seed_never_appears_in_stdout(monkeypatch, capsys) -> None:
    unique_seed = "deadbeef" * 8  # 64 hex
    env = dict(VALID_ENV)
    env["ANVIANTA_KEETA_SEED"] = unique_seed
    _set_env(monkeypatch, env)
    rc = MODULE.main(["--dry-check"])
    assert rc == 0
    captured = capsys.readouterr()
    assert unique_seed not in captured.out
    assert unique_seed not in captured.err


def test_dry_check_accepts_valid_env_and_prints_payload(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, VALID_ENV)
    rc = MODULE.main(["--dry-check"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "ARENA_ROUND_PROOF" in out
    assert "ANVIANTA" in out
    assert "sha256:" in out


def test_payload_hash_is_deterministic_and_sha256_prefixed() -> None:
    payload, payload_hash = MODULE.deterministic_payload()
    assert payload["project"] == "ANVIANTA"
    assert payload["proof_type"] == "ARENA_ROUND_PROOF"
    assert payload["mode"] == "manual_testnet_anchor_experiment"
    assert payload["round_manifest_hash"].startswith("sha256:")
    assert payload["leaderboard_hash"].startswith("sha256:")
    assert payload_hash.startswith("sha256:")
    # Stable across calls.
    payload_again, payload_hash_again = MODULE.deterministic_payload()
    assert payload == payload_again
    assert payload_hash == payload_hash_again
    # Hash is real sha256 of the payload's canonical form.
    expected_round = (
        "sha256:"
        + hashlib.sha256(
            b"ANVIANTA::ROUND_MANIFEST::manual_testnet_anchor_experiment::v1"
        ).hexdigest()
    )
    assert payload["round_manifest_hash"] == expected_round


def test_refuses_unknown_mode(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, VALID_ENV)
    with pytest.raises(SystemExit):
        MODULE.main(["--mode", "do-anything"])


def test_refuses_negative_timeout(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, VALID_ENV)
    rc = MODULE.main(["--mode", "status-only", "--timeout-ms", "-1"])
    assert rc == 2
    assert "timeout" in capsys.readouterr().err.lower()


def test_refuses_excessive_timeout(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, VALID_ENV)
    rc = MODULE.main(["--mode", "status-only", "--timeout-ms", str(60 * 60 * 1000 + 1)])
    assert rc == 2
    assert "timeout" in capsys.readouterr().err.lower()


def test_run_without_mode_or_dry_check_refuses(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, VALID_ENV)
    rc = MODULE.main([])
    assert rc == 2
    assert "--mode" in capsys.readouterr().err


def test_artifact_directory_is_created(monkeypatch, tmp_path, capsys) -> None:
    _set_env(monkeypatch, VALID_ENV)
    # Re-target EXPERIMENT_DIR to a tmp path; the launcher creates it during main().
    monkeypatch.setattr(MODULE, "EXPERIMENT_DIR", tmp_path / "experiments")
    rc = MODULE.main(["--dry-check"])
    assert rc == 0
    assert (tmp_path / "experiments").is_dir()


def test_supported_modes_match_spec() -> None:
    assert set(MODULE.SUPPORTED_MODES) == {
        "status-only",
        "recover-false",
        "recover-true",
        "set-info",
        "recover-then-set-info",
        "fresh-client-set-info",
    }


def test_manual_confirm_string_is_exact() -> None:
    assert (
        MODULE.MANUAL_CONFIRM_EXPECTED
        == "I_UNDERSTAND_THIS_SUBMITS_TO_KEETA_TESTNET"
    )


def test_no_secret_leakage_in_payload() -> None:
    payload, _ = MODULE.deterministic_payload()
    serialized = json.dumps(payload).lower()
    for forbidden in ("seed", "private", "secret", "passphrase", "mnemonic"):
        assert forbidden not in serialized


# --- Metadata description validation -----------------------------------


def test_canonical_description_is_ascii_hyphen_only() -> None:
    assert "—" not in MODULE.CANONICAL_SET_INFO_DESCRIPTION
    assert "–" not in MODULE.CANONICAL_SET_INFO_DESCRIPTION
    # Plain ASCII hyphen-minus is present.
    assert "-" in MODULE.CANONICAL_SET_INFO_DESCRIPTION


def test_canonical_description_passes_keeta_regex() -> None:
    assert (
        MODULE.validate_account_info_description(
            MODULE.CANONICAL_SET_INFO_DESCRIPTION
        )
        is None
    )


def test_validator_rejects_em_dash() -> None:
    bad = "ANVIANTA manual testnet anchor experiment — compact proof reference."
    reason = MODULE.validate_account_info_description(bad)
    assert reason is not None
    assert "U+2014" in reason  # em dash code point


def test_validator_rejects_en_dash() -> None:
    bad = "ANVIANTA manual testnet anchor experiment – compact proof reference."
    reason = MODULE.validate_account_info_description(bad)
    assert reason is not None
    assert "U+2013" in reason


def test_validator_rejects_smart_quotes() -> None:
    bad = "ANVIANTA “proof” reference"
    reason = MODULE.validate_account_info_description(bad)
    assert reason is not None
    # At least the left double quote should be flagged.
    assert "U+201C" in reason or "U+201D" in reason


def test_validator_accepts_ascii_hyphen() -> None:
    assert (
        MODULE.validate_account_info_description(
            "ANVIANTA manual testnet anchor experiment - compact proof reference."
        )
        is None
    )


def test_validator_accepts_empty_string() -> None:
    assert MODULE.validate_account_info_description("") is None


def test_validator_rejects_over_max_length() -> None:
    too_long = "a" * (MODULE.ACCOUNT_INFO_DESCRIPTION_MAX_LEN + 1)
    reason = MODULE.validate_account_info_description(too_long)
    assert reason is not None
    assert "exceeds max" in reason


def test_validator_accepts_exact_max_length() -> None:
    boundary = "a" * MODULE.ACCOUNT_INFO_DESCRIPTION_MAX_LEN
    assert MODULE.validate_account_info_description(boundary) is None


def test_validator_max_length_is_250() -> None:
    assert MODULE.ACCOUNT_INFO_DESCRIPTION_MAX_LEN == 250


def test_validator_rejects_non_string() -> None:
    # The validator must defend against accidental non-string input.
    assert MODULE.validate_account_info_description(None) is not None  # type: ignore[arg-type]
    assert MODULE.validate_account_info_description(123) is not None  # type: ignore[arg-type]


def test_dry_check_reports_description_ok(monkeypatch, capsys) -> None:
    _set_env(monkeypatch, VALID_ENV)
    rc = MODULE.main(["--dry-check"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Account info description: OK" in out


def test_validator_error_message_does_not_leak_seed() -> None:
    leaky = "abcdefabcdef" * 8  # 96 chars; not a seed shape but a stand-in
    reason = MODULE.validate_account_info_description(leaky + "—")
    assert reason is not None
    # Reason must describe code points, not echo the input string.
    assert leaky not in reason


def test_seed_never_appears_in_description_validator_output(capsys) -> None:
    seed = "feedfacecafebeef" * 4  # 64 hex
    # Validator should not be called with the seed, but if it were, the seed
    # text itself must not be returned to callers.
    reason = MODULE.validate_account_info_description(seed + "—garbage")
    assert reason is not None
    assert seed not in reason
