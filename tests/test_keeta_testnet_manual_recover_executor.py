from __future__ import annotations

import json
import socket
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.proof.keeta_testnet_manual_recover_executor import (
    RECOVER_FAILURE_CLASS,
    evaluate_keeta_testnet_manual_recover_gates,
    export_keeta_testnet_manual_recover_result,
    run_keeta_testnet_manual_recover_executor,
)


def _recoverable_submit_result() -> dict[str, object]:
    return {
        "schema_version": "agent_arena.keeta_testnet_manual_submit_result.v1",
        "status": {
            "status": "SUBMIT_FAILED",
            "submit_attempted": True,
            "submit_succeeded": False,
            "submit_failed": True,
        },
        "receipt": {
            "tx_hash": None,
            "receipt_status": None,
            "error_summary": (
                "RuntimeError: NETWORK_CONSENSUS_VOTE_CONFLICT: We cannot vote for this block; "
                "existing vote for a successor is still valid."
            ),
        },
    }


def _non_recoverable_submit_result() -> dict[str, object]:
    return {
        "schema_version": "agent_arena.keeta_testnet_manual_submit_result.v1",
        "status": {
            "status": "SUBMIT_SUCCEEDED",
            "submit_attempted": True,
            "submit_succeeded": True,
            "submit_failed": False,
        },
        "receipt": {
            "tx_hash": "0xabc123",
            "receipt_status": "TESTNET_SUBMIT_OK",
            "error_summary": None,
        },
    }


def _set_valid_recover_gates(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_RECOVER_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv(
        "ANVIANTA_KEETA_RECOVER_CONFIRM",
        "I_UNDERSTAND_THIS_ATTEMPTS_TESTNET_RECOVER",
    )
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "ab" * 32)


def test_default_dry_run_does_not_call_recover(monkeypatch) -> None:
    _set_valid_recover_gates(monkeypatch)
    calls = 0

    def _recoverer() -> dict[str, object]:
        nonlocal calls
        calls += 1
        return {"recover_status": "TESTNET_RECOVER_OK", "tx_hash": "0xdeadbeef"}

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=False,
        submit_result_override=_recoverable_submit_result(),
        recoverer=_recoverer,
    )
    assert result.status.status == "DRY_RUN_ONLY"
    assert result.status.recover_attempted is False
    assert calls == 0


def test_no_recover_without_attempt_recover_flag(monkeypatch) -> None:
    _set_valid_recover_gates(monkeypatch)
    calls = 0

    def _recoverer() -> dict[str, object]:
        nonlocal calls
        calls += 1
        return {"recover_status": "TESTNET_RECOVER_OK", "tx_hash": "0xdeadbeef"}

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=False,
        submit_result_override=_recoverable_submit_result(),
        recoverer=_recoverer,
    )
    assert result.status.status == "DRY_RUN_ONLY"
    assert result.receipt.recover_attempted is False
    assert calls == 0


def test_env_gates_missing_block_recover(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_RECOVER_ENABLED", "false")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "mainnet")
    monkeypatch.setenv("ANVIANTA_KEETA_RECOVER_CONFIRM", "nope")
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "ab" * 32)
    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=True,
        submit_result_override=_recoverable_submit_result(),
    )
    assert result.status.status == "BLOCKED_BY_ENV_GATES"
    assert result.status.recover_attempted is False


def test_signer_missing_blocks_recover(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_RECOVER_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv(
        "ANVIANTA_KEETA_RECOVER_CONFIRM",
        "I_UNDERSTAND_THIS_ATTEMPTS_TESTNET_RECOVER",
    )
    monkeypatch.delenv("ANVIANTA_KEETA_SEED", raising=False)

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=True,
        submit_result_override=_recoverable_submit_result(),
    )
    assert result.status.status == "BLOCKED_MISSING_SIGNER_CONFIG"
    assert result.status.recover_attempted is False


def test_invalid_seed_format_blocks_recover(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_RECOVER_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv(
        "ANVIANTA_KEETA_RECOVER_CONFIRM",
        "I_UNDERSTAND_THIS_ATTEMPTS_TESTNET_RECOVER",
    )
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "not-a-32-byte-hex-seed")

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=True,
        submit_result_override=_recoverable_submit_result(),
    )
    assert result.status.status == "BLOCKED_INVALID_SIGNER_FORMAT"
    assert result.status.recover_attempted is False


def test_non_vote_conflict_submit_state_blocks_recover(monkeypatch) -> None:
    _set_valid_recover_gates(monkeypatch)
    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=True,
        submit_result_override=_non_recoverable_submit_result(),
    )
    assert result.status.status == "BLOCKED_NOT_RECOVERABLE_SUBMIT_STATE"
    assert result.request.source_manual_submit_failure_class is None
    assert result.status.recover_attempted is False


def test_vote_conflict_state_and_gates_allow_recover_boundary_call_mocked_only(monkeypatch) -> None:
    _set_valid_recover_gates(monkeypatch)
    calls = 0

    def _recoverer() -> dict[str, object]:
        nonlocal calls
        calls += 1
        return {
            "recover_status": "TESTNET_RECOVER_OK",
            "tx_hash": "0xrecoverok",
            "voteStaple": {"hash": "0xrecoverok"},
        }

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=True,
        submit_result_override=_recoverable_submit_result(),
        recoverer=_recoverer,
    )

    assert calls == 1
    assert result.request.source_manual_submit_failure_class == RECOVER_FAILURE_CLASS
    assert result.status.status == "RECOVER_SUCCEEDED"
    assert result.status.recover_attempted is True
    assert result.status.recover_succeeded is True
    assert result.receipt.recover_attempted is True
    assert result.receipt.recover_succeeded is True
    assert result.receipt.tx_hash == "0xrecoverok"
    assert result.receipt.receipt_status == "TESTNET_RECOVER_OK"


def test_successful_mocked_recover_produces_receipt(monkeypatch) -> None:
    _set_valid_recover_gates(monkeypatch)

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=True,
        submit_result_override=_recoverable_submit_result(),
        recoverer=lambda: {"recover_status": "TESTNET_RECOVER_OK", "tx_hash": "0xtxhash"},
    )
    assert result.status.status == "RECOVER_SUCCEEDED"
    assert result.receipt.error_summary is None
    assert result.receipt.tx_hash == "0xtxhash"
    assert result.receipt.receipt_status == "TESTNET_RECOVER_OK"


def test_failed_mocked_recover_produces_sanitized_error(monkeypatch) -> None:
    _set_valid_recover_gates(monkeypatch)

    def _recoverer() -> dict[str, object]:
        raise RuntimeError(
            "recover failed: previous votes=[{\"issuer\":\"internal\",\"signature\":\"redact\"}] "
            "ANVIANTA_KEETA_SEED=should-not-leak"
        )

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=True,
        submit_result_override=_recoverable_submit_result(),
        recoverer=_recoverer,
    )

    assert result.status.status == "RECOVER_FAILED"
    assert result.status.recover_failed is True
    assert result.receipt.error_summary is not None
    lowered = result.receipt.error_summary.lower()
    assert "anvianta_keeta_seed" not in lowered
    assert "previous votes" not in lowered
    assert len(result.receipt.error_summary) <= 500


def test_mocked_recover_timeout_produces_recover_timeout_artifact(monkeypatch, tmp_path: Path) -> None:
    _set_valid_recover_gates(monkeypatch)

    def _recoverer() -> dict[str, object]:
        raise TimeoutError("Keeta bridge recover:testnet timed out after 120.0s; ANVIANTA_KEETA_SEED=should-not-leak")

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=True,
        submit_result_override=_recoverable_submit_result(),
        recoverer=_recoverer,
    )

    assert result.status.status == "RECOVER_TIMEOUT"
    assert result.status.recover_attempted is True
    assert result.status.recover_succeeded is False
    assert result.status.recover_failed is True
    assert result.receipt.tx_hash is None
    assert result.receipt.error_summary is not None
    assert "timed out" in result.receipt.error_summary.lower()
    assert "anvianta_keeta_seed" not in result.receipt.error_summary.lower()

    built = export_keeta_testnet_manual_recover_result(
        result=result,
        result_path=tmp_path / "keeta_testnet_manual_recover_result.json",
        manifest_path=tmp_path / "keeta_testnet_manual_recover_manifest.json",
    )
    serialized = json.dumps(
        {"result": built.result.model_dump(mode="json"), "manifest": built.manifest.model_dump(mode="json")}
    ).lower()
    assert "anvianta_keeta_seed" not in serialized
    assert '"private_key":' not in serialized


def test_interrupted_recover_produces_bounded_interrupted_result(monkeypatch, tmp_path: Path) -> None:
    _set_valid_recover_gates(monkeypatch)

    def _recoverer() -> dict[str, object]:
        raise KeyboardInterrupt()

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=True,
        submit_result_override=_recoverable_submit_result(),
        recoverer=_recoverer,
    )

    assert result.status.status == "RECOVER_INTERRUPTED"
    assert result.status.recover_attempted is True
    assert result.status.recover_succeeded is False
    assert result.status.recover_failed is True
    assert result.receipt.tx_hash is None
    assert result.receipt.error_summary is not None
    assert len(result.receipt.error_summary) <= 500

    built = export_keeta_testnet_manual_recover_result(
        result=result,
        result_path=tmp_path / "keeta_testnet_manual_recover_result.json",
        manifest_path=tmp_path / "keeta_testnet_manual_recover_manifest.json",
    )
    serialized = json.dumps(
        {"result": built.result.model_dump(mode="json"), "manifest": built.manifest.model_dump(mode="json")}
    ).lower()
    assert "anvianta_keeta_seed" not in serialized
    assert '"private_key":' not in serialized


def test_no_seed_leakage(monkeypatch, tmp_path: Path) -> None:
    _set_valid_recover_gates(monkeypatch)

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=False,
        submit_result_override=_recoverable_submit_result(),
    )
    built = export_keeta_testnet_manual_recover_result(
        result=result,
        result_path=tmp_path / "keeta_testnet_manual_recover_result.json",
        manifest_path=tmp_path / "keeta_testnet_manual_recover_manifest.json",
    )

    serialized = json.dumps(
        {"result": built.result.model_dump(mode="json"), "manifest": built.manifest.model_dump(mode="json")}
    ).lower()
    assert "anvianta_keeta_seed" not in serialized
    assert '"private_key":' not in serialized


def test_no_retry_automation_one_command_one_attempt_only(monkeypatch) -> None:
    _set_valid_recover_gates(monkeypatch)
    calls = 0

    def _recoverer() -> dict[str, object]:
        nonlocal calls
        calls += 1
        raise RuntimeError("recover failed once")

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=True,
        submit_result_override=_recoverable_submit_result(),
        recoverer=_recoverer,
    )

    assert calls == 1
    assert result.status.recover_attempted is True
    assert result.status.recover_failed is True
    assert result.one_command_one_attempt_only is True
    assert result.no_automatic_retry is True


def test_deterministic_repeated_output(monkeypatch, tmp_path: Path) -> None:
    _set_valid_recover_gates(monkeypatch)
    result_path = tmp_path / "deterministic_result.json"
    manifest_path = tmp_path / "deterministic_manifest.json"

    def _build() -> tuple[str, str]:
        result = run_keeta_testnet_manual_recover_executor(
            attempt_recover=False,
            submit_result_override=_recoverable_submit_result(),
            requested_at=datetime(2026, 5, 11, 10, 0, 0, tzinfo=UTC),
            generated_at=datetime(2026, 5, 11, 10, 0, 0, tzinfo=UTC),
        )
        built = export_keeta_testnet_manual_recover_result(
            result=result,
            result_path=result_path,
            manifest_path=manifest_path,
            generated_at=datetime(2026, 5, 11, 10, 0, 0, tzinfo=UTC),
        )
        return (
            json.dumps(built.result.model_dump(mode="json"), sort_keys=True),
            json.dumps(built.manifest.model_dump(mode="json"), sort_keys=True),
        )

    a = _build()
    b = _build()
    assert a == b


def test_no_network_calls_in_dry_run(monkeypatch) -> None:
    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in manual recover executor")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=False,
        submit_result_override=_recoverable_submit_result(),
    )
    assert result.status.status == "DRY_RUN_ONLY"


def test_source_artifact_missing_fails_clearly(tmp_path: Path) -> None:
    missing = tmp_path / "missing_submit_result.json"
    try:
        run_keeta_testnet_manual_recover_executor(
            attempt_recover=False,
            source_manual_submit_result_path=missing,
        )
        raise AssertionError("expected missing submit result artifact failure")
    except FileNotFoundError as exc:
        assert "Missing required manual submit result artifact" in str(exc)
        assert str(missing) in str(exc)


def test_recover_consumes_explicit_source_submit_result_path(monkeypatch, tmp_path: Path) -> None:
    _set_valid_recover_gates(monkeypatch)
    source_path = tmp_path / "submit_result_vote_conflict.json"
    source_path.write_text(json.dumps(_recoverable_submit_result(), indent=2) + "\n", encoding="utf-8")

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=False,
        source_manual_submit_result_path=source_path,
    )

    assert result.status.status == "DRY_RUN_ONLY"
    assert result.request.source_manual_submit_result_hash.startswith("sha256:")
    assert result.request.source_manual_submit_result_path.endswith("submit_result_vote_conflict.json")
    assert result.request.source_manual_submit_result_schema_version == "agent_arena.keeta_testnet_manual_submit_result.v1"


def test_recover_blocks_when_explicit_source_is_audit_artifact(monkeypatch, tmp_path: Path) -> None:
    _set_valid_recover_gates(monkeypatch)
    source_path = tmp_path / "keeta_manual_recover_executor_safety_audit_v1.json"
    source_path.write_text(
        json.dumps(
            {
                "schema_version": "agent_arena.keeta_manual_recover_executor_safety_audit.v1",
                "audit_status": "PASS",
                "evidence": {"note": "not a submit result artifact"},
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    calls = 0

    def _recoverer() -> dict[str, object]:
        nonlocal calls
        calls += 1
        return {"recover_status": "TESTNET_RECOVER_OK", "tx_hash": "0xdeadbeef"}

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=True,
        source_manual_submit_result_path=source_path,
        recoverer=_recoverer,
    )

    assert result.status.status == "BLOCKED_NOT_RECOVERABLE_SUBMIT_STATE"
    assert result.status.recover_attempted is False
    assert result.request.source_manual_submit_result_schema_version == "agent_arena.keeta_manual_recover_executor_safety_audit.v1"
    assert calls == 0
    gate_map = {row.gate_id: row.passed for row in result.safety_gates}
    assert gate_map["source_artifact_schema_is_manual_submit_result"] is False


def test_recoverable_explicit_source_passes_gate_and_mocked_recover(monkeypatch, tmp_path: Path) -> None:
    _set_valid_recover_gates(monkeypatch)
    source_path = tmp_path / "submit_result_recoverable.json"
    source_path.write_text(json.dumps(_recoverable_submit_result(), indent=2) + "\n", encoding="utf-8")
    calls = 0

    def _recoverer() -> dict[str, object]:
        nonlocal calls
        calls += 1
        return {"recover_status": "TESTNET_RECOVER_OK", "tx_hash": "0xrecoverok"}

    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=True,
        source_manual_submit_result_path=source_path,
        recoverer=_recoverer,
    )

    assert result.status.status == "RECOVER_SUCCEEDED"
    assert result.status.recover_attempted is True
    assert result.request.source_manual_submit_result_path.endswith("submit_result_recoverable.json")
    assert calls == 1


def test_evaluate_gate_blocks_non_recoverable_state() -> None:
    result = run_keeta_testnet_manual_recover_executor(
        attempt_recover=False,
        submit_result_override=_non_recoverable_submit_result(),
    )
    status_value, _, _, _, should_attempt = evaluate_keeta_testnet_manual_recover_gates(
        request=result.request.model_copy(update={"attempt_recover": True})
    )
    assert status_value == "BLOCKED_BY_ENV_GATES" or status_value == "BLOCKED_NOT_RECOVERABLE_SUBMIT_STATE"
    assert should_attempt is False
