from __future__ import annotations

import json
import socket
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.keeta_testnet_submit_payload_wiring_v1 import KeetaTestnetSubmitPayloadWiringV1
from agent_arena.contracts.keeta_testnet_submit_preflight_snapshot_v1 import KeetaTestnetSubmitPreflightSnapshotV1
from agent_arena.proof.keeta_testnet_manual_submit_executor import (
    build_keeta_testnet_manual_submit_request,
    evaluate_keeta_testnet_manual_submit_gates,
    export_keeta_testnet_manual_submit_result,
    run_keeta_testnet_manual_submit_executor,
)
from scripts.run_keeta_testnet_submit_payload_wiring_demo import run_keeta_testnet_submit_payload_wiring_demo
from scripts.run_keeta_testnet_submit_preflight_snapshot_demo import run_keeta_testnet_submit_preflight_snapshot_demo

ROOT = Path(__file__).resolve().parents[1]


def _upstream() -> tuple[KeetaTestnetSubmitPreflightSnapshotV1, KeetaTestnetSubmitPayloadWiringV1]:
    preflight_demo = run_keeta_testnet_submit_preflight_snapshot_demo()
    wiring_demo = run_keeta_testnet_submit_payload_wiring_demo()
    return (
        KeetaTestnetSubmitPreflightSnapshotV1.model_validate(preflight_demo["snapshot"]),
        KeetaTestnetSubmitPayloadWiringV1.model_validate(wiring_demo["wiring"]),
    )


def test_default_is_dry_run_only(monkeypatch) -> None:
    monkeypatch.delenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", raising=False)
    monkeypatch.delenv("ANVIANTA_KEETA_TESTNET_NETWORK", raising=False)
    monkeypatch.delenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", raising=False)
    preflight, wiring = _upstream()
    result = run_keeta_testnet_manual_submit_executor(preflight_snapshot=preflight, payload_wiring=wiring, attempt_submit=False)
    assert result.status.status == "DRY_RUN_ONLY"
    assert result.status.submit_attempted is False


def test_missing_env_gates_blocks_when_attempt_submit(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "false")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "not-testnet")
    monkeypatch.setenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", "nope")
    preflight, wiring = _upstream()
    result = run_keeta_testnet_manual_submit_executor(preflight_snapshot=preflight, payload_wiring=wiring, attempt_submit=True)
    assert result.status.status == "BLOCKED_BY_ENV_GATES"


def test_missing_cli_flag_blocks_even_if_env_gates_true(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", "I_UNDERSTAND_THIS_WRITES_TO_TESTNET")
    preflight, wiring = _upstream()
    result = run_keeta_testnet_manual_submit_executor(preflight_snapshot=preflight, payload_wiring=wiring, attempt_submit=False)
    assert result.status.status == "DRY_RUN_ONLY"


def test_invalid_preflight_blocks(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", "I_UNDERSTAND_THIS_WRITES_TO_TESTNET")
    preflight, wiring = _upstream()
    invalid = preflight.model_copy(
        update={"status": preflight.status.model_copy(update={"status": "NOT_READY"})}
    )
    result = run_keeta_testnet_manual_submit_executor(preflight_snapshot=invalid, payload_wiring=wiring, attempt_submit=True)
    assert result.status.status == "BLOCKED_BY_PREFLIGHT"


def test_wrong_candidate_type_blocks() -> None:
    preflight, wiring = _upstream()
    request = build_keeta_testnet_manual_submit_request(preflight_snapshot=preflight, payload_wiring=wiring, attempt_submit=True)
    bad = request.model_copy(
        update={
            "selected_payload_candidate_type": "MINIMAL_REQUIRED_FIELDS",
            "preflight_status": "READY_FOR_MANUAL_TESTNET_ATTEMPT",
            "env_gate_summary": {
                "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED": True,
                "ANVIANTA_KEETA_TESTNET_NETWORK": True,
                "ANVIANTA_KEETA_SET_INFO_CONFIRM": True,
            },
            "signer_config_presence": {"seed_env_present": True},
        }
    )
    status, _, _, _, should_attempt = evaluate_keeta_testnet_manual_submit_gates(request=bad)
    assert status == "BLOCKED_UNSAFE_PAYLOAD"
    assert should_attempt is False


def test_wrong_sdk_method_blocks() -> None:
    preflight, wiring = _upstream()
    request = build_keeta_testnet_manual_submit_request(preflight_snapshot=preflight, payload_wiring=wiring, attempt_submit=True)
    bad = request.model_copy(
        update={
            "expected_sdk_method": "UserClient.send",
            "preflight_status": "READY_FOR_MANUAL_TESTNET_ATTEMPT",
            "env_gate_summary": {
                "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED": True,
                "ANVIANTA_KEETA_TESTNET_NETWORK": True,
                "ANVIANTA_KEETA_SET_INFO_CONFIRM": True,
            },
            "signer_config_presence": {"seed_env_present": True},
        }
    )
    status, _, _, _, should_attempt = evaluate_keeta_testnet_manual_submit_gates(request=bad)
    assert status == "SDK_METHOD_UNAVAILABLE"
    assert should_attempt is False


def test_missing_signer_config_blocks(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", "I_UNDERSTAND_THIS_WRITES_TO_TESTNET")
    monkeypatch.delenv("ANVIANTA_KEETA_SEED", raising=False)
    preflight, wiring = _upstream()
    ready_preflight = preflight.model_copy(
        update={"status": preflight.status.model_copy(update={"status": "READY_FOR_MANUAL_TESTNET_ATTEMPT"})}
    )
    result = run_keeta_testnet_manual_submit_executor(
        preflight_snapshot=ready_preflight,
        payload_wiring=wiring,
        attempt_submit=True,
    )
    assert result.status.status == "BLOCKED_MISSING_SIGNER_CONFIG"


def test_mnemonic_seed_blocks_before_bridge(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", "I_UNDERSTAND_THIS_WRITES_TO_TESTNET")
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "word1 word2 word3 word4 word5 word6 word7 word8 word9 word10 word11 word12")
    preflight, wiring = _upstream()
    ready_preflight = preflight.model_copy(
        update={"status": preflight.status.model_copy(update={"status": "READY_FOR_MANUAL_TESTNET_ATTEMPT"})}
    )
    called = False

    def _submitter() -> dict[str, object]:
        nonlocal called
        called = True
        return {"submit_status": "TESTNET_SUBMIT_OK", "tx_hash": "0xdeadbeef", "mode": "metadata_set_info"}

    result = run_keeta_testnet_manual_submit_executor(
        preflight_snapshot=ready_preflight,
        payload_wiring=wiring,
        attempt_submit=True,
        submitter=_submitter,
    )
    assert result.status.status == "BLOCKED_INVALID_SIGNER_FORMAT"
    assert result.status.submit_attempted is False
    assert result.receipt.tx_hash is None
    assert called is False


def test_wrong_length_hex_seed_blocks_before_bridge(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", "I_UNDERSTAND_THIS_WRITES_TO_TESTNET")
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "AA" * 31)
    preflight, wiring = _upstream()
    called = False

    def _submitter() -> dict[str, object]:
        nonlocal called
        called = True
        return {"submit_status": "TESTNET_SUBMIT_OK", "tx_hash": "0xdeadbeef", "mode": "metadata_set_info"}

    result = run_keeta_testnet_manual_submit_executor(
        preflight_snapshot=preflight,
        payload_wiring=wiring,
        attempt_submit=True,
        submitter=_submitter,
    )
    assert result.status.status == "BLOCKED_INVALID_SIGNER_FORMAT"
    assert result.status.submit_attempted is False
    assert result.receipt.tx_hash is None
    assert called is False


def test_non_hex_seed_blocks_before_bridge(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", "I_UNDERSTAND_THIS_WRITES_TO_TESTNET")
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "ZZ" * 32)
    preflight, wiring = _upstream()
    called = False

    def _submitter() -> dict[str, object]:
        nonlocal called
        called = True
        return {"submit_status": "TESTNET_SUBMIT_OK", "tx_hash": "0xdeadbeef", "mode": "metadata_set_info"}

    result = run_keeta_testnet_manual_submit_executor(
        preflight_snapshot=preflight,
        payload_wiring=wiring,
        attempt_submit=True,
        submitter=_submitter,
    )
    assert result.status.status == "BLOCKED_INVALID_SIGNER_FORMAT"
    assert result.status.submit_attempted is False
    assert result.receipt.tx_hash is None
    assert called is False


def test_valid_looking_seed_format_passes_validation_without_submit(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", "I_UNDERSTAND_THIS_WRITES_TO_TESTNET")
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "ab" * 32)
    preflight, wiring = _upstream()
    called = False

    def _submitter() -> dict[str, object]:
        nonlocal called
        called = True
        return {"submit_status": "TESTNET_SUBMIT_OK", "tx_hash": "0xdeadbeef", "mode": "metadata_set_info"}

    result = run_keeta_testnet_manual_submit_executor(
        preflight_snapshot=preflight,
        payload_wiring=wiring,
        attempt_submit=False,
        submitter=_submitter,
    )
    assert result.status.status == "DRY_RUN_ONLY"
    assert result.status.submit_attempted is False
    assert called is False
    gate_map = {row.gate_id: row.passed for row in result.safety_gates}
    assert gate_map["signer_seed_format_valid"] is True


def test_vote_conflict_bridge_error_maps_to_sanitized_submit_failed(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", "I_UNDERSTAND_THIS_WRITES_TO_TESTNET")
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "ab" * 32)
    preflight, wiring = _upstream()
    ready_preflight = preflight.model_copy(
        update={"status": preflight.status.model_copy(update={"status": "READY_FOR_MANUAL_TESTNET_ATTEMPT"})}
    )
    calls = 0

    def _submitter() -> dict[str, object]:
        nonlocal calls
        calls += 1
        raise RuntimeError(
            "Keeta bridge submit:testnet failed: We cannot vote for this block, "
            "we have an existing vote for a successor (previous votes = "
            "[{\"issuer\":\"keeta_previous_vote_internal\",\"signature\":\"redact-me\"}]); "
            "ANVIANTA_KEETA_SEED=should-not-leak"
        )

    result = run_keeta_testnet_manual_submit_executor(
        preflight_snapshot=ready_preflight,
        payload_wiring=wiring,
        attempt_submit=True,
        submitter=_submitter,
    )

    assert calls == 1
    assert result.status.status == "SUBMIT_FAILED"
    assert result.status.submit_attempted is True
    assert result.status.submit_succeeded is False
    assert result.status.submit_failed is True
    assert result.receipt.tx_hash is None
    assert result.receipt.error_summary is not None
    assert "NETWORK_CONSENSUS_VOTE_CONFLICT" in result.receipt.error_summary
    assert "existing vote for a successor" in result.receipt.error_summary
    assert "previous votes" not in result.receipt.error_summary.lower()
    assert "keeta_previous_vote_internal" not in result.receipt.error_summary
    assert "ANVIANTA_KEETA_SEED" not in result.receipt.error_summary
    assert len(result.receipt.error_summary) <= 500

    built = export_keeta_testnet_manual_submit_result(
        result=result,
        result_path=tmp_path / "keeta_testnet_manual_submit_result.json",
        manifest_path=tmp_path / "keeta_testnet_manual_submit_manifest.json",
    )
    serialized = json.dumps(
        {"result": built.result.model_dump(mode="json"), "manifest": built.manifest.model_dump(mode="json")}
    ).lower()
    assert "anvianta_keeta_seed" not in serialized
    assert "keeta_previous_vote_internal" not in serialized
    assert "redact-me" not in serialized


def test_no_secrets_private_keys_in_result_artifact(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("ANVIANTA_KEETA_SEED", raising=False)
    preflight, wiring = _upstream()
    result = run_keeta_testnet_manual_submit_executor(preflight_snapshot=preflight, payload_wiring=wiring, attempt_submit=False)
    built = export_keeta_testnet_manual_submit_result(
        result=result,
        result_path=tmp_path / "keeta_testnet_manual_submit_result.json",
        manifest_path=tmp_path / "keeta_testnet_manual_submit_manifest.json",
    )
    serialized = json.dumps(
        {"result": built.result.model_dump(mode="json"), "manifest": built.manifest.model_dump(mode="json")}
    ).lower()
    assert "anvianta_keeta_seed" not in serialized
    assert '"private_key":' not in serialized


def test_export_writes_latest_and_history_snapshots(tmp_path: Path) -> None:
    preflight, wiring = _upstream()
    result = run_keeta_testnet_manual_submit_executor(
        preflight_snapshot=preflight,
        payload_wiring=wiring,
        attempt_submit=False,
        generated_at=datetime(2026, 5, 11, 10, 0, 0, tzinfo=UTC),
    )
    result_path = tmp_path / "keeta_testnet_manual_submit_result.json"
    manifest_path = tmp_path / "keeta_testnet_manual_submit_manifest.json"
    history_dir = tmp_path / "history"
    history_manifest_path = history_dir / "submit_history_manifest.json"

    built = export_keeta_testnet_manual_submit_result(
        result=result,
        result_path=result_path,
        manifest_path=manifest_path,
        history_dir=history_dir,
        history_manifest_path=history_manifest_path,
        generated_at=datetime(2026, 5, 11, 10, 0, 0, tzinfo=UTC),
    )

    assert result_path.exists()
    assert manifest_path.exists()
    assert history_manifest_path.exists()

    history_manifest = json.loads(history_manifest_path.read_text(encoding="utf-8"))
    assert history_manifest["schema_version"] == "agent_arena.keeta_testnet_manual_submit_history_manifest.v1"
    assert history_manifest["project"] == "ANVIANTA"
    assert isinstance(history_manifest["entries"], list)
    assert len(history_manifest["entries"]) == 1

    entry = history_manifest["entries"][0]
    expected_keys = [
        "snapshot_id",
        "created_at",
        "source_status",
        "submit_attempted",
        "submit_succeeded",
        "failure_class",
        "tx_hash",
        "result_hash",
        "manifest_hash",
        "result_relative_path",
        "manifest_relative_path",
    ]
    assert list(entry.keys()) == expected_keys
    assert entry["result_hash"] == built.result.result_hash
    assert entry["manifest_hash"] == built.manifest.manifest_hash
    assert Path(entry["result_relative_path"]).is_absolute() is False
    assert Path(entry["manifest_relative_path"]).is_absolute() is False

    snapshot_result_path = (ROOT / entry["result_relative_path"]).resolve()
    snapshot_manifest_path = (ROOT / entry["manifest_relative_path"]).resolve()
    assert snapshot_result_path.exists()
    assert snapshot_manifest_path.exists()
    snapshot_result = json.loads(snapshot_result_path.read_text(encoding="utf-8"))
    snapshot_manifest = json.loads(snapshot_manifest_path.read_text(encoding="utf-8"))
    assert snapshot_result["result_hash"] == built.result.result_hash
    assert snapshot_manifest["manifest_hash"] == built.manifest.manifest_hash


def test_history_manifest_appends_and_dry_run_does_not_erase_previous_history(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", "I_UNDERSTAND_THIS_WRITES_TO_TESTNET")
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "ab" * 32)
    preflight, wiring = _upstream()
    ready_preflight = preflight.model_copy(
        update={"status": preflight.status.model_copy(update={"status": "READY_FOR_MANUAL_TESTNET_ATTEMPT"})}
    )
    history_dir = tmp_path / "history"
    history_manifest_path = history_dir / "submit_history_manifest.json"

    first = run_keeta_testnet_manual_submit_executor(
        preflight_snapshot=ready_preflight,
        payload_wiring=wiring,
        attempt_submit=True,
        generated_at=datetime(2026, 5, 11, 10, 1, 0, tzinfo=UTC),
        submitter=lambda: {"submit_status": "TESTNET_SUBMIT_OK", "tx_hash": "0xabc"},
    )
    export_keeta_testnet_manual_submit_result(
        result=first,
        result_path=tmp_path / "latest_result.json",
        manifest_path=tmp_path / "latest_manifest.json",
        history_dir=history_dir,
        history_manifest_path=history_manifest_path,
        generated_at=datetime(2026, 5, 11, 10, 1, 0, tzinfo=UTC),
    )

    second = run_keeta_testnet_manual_submit_executor(
        preflight_snapshot=ready_preflight,
        payload_wiring=wiring,
        attempt_submit=False,
        generated_at=datetime(2026, 5, 11, 10, 2, 0, tzinfo=UTC),
    )
    export_keeta_testnet_manual_submit_result(
        result=second,
        result_path=tmp_path / "latest_result.json",
        manifest_path=tmp_path / "latest_manifest.json",
        history_dir=history_dir,
        history_manifest_path=history_manifest_path,
        generated_at=datetime(2026, 5, 11, 10, 2, 0, tzinfo=UTC),
    )

    history_manifest = json.loads(history_manifest_path.read_text(encoding="utf-8"))
    entries = history_manifest["entries"]
    assert len(entries) == 2
    assert entries[0]["source_status"] == "SUBMIT_SUCCEEDED"
    assert entries[0]["submit_attempted"] is True
    assert entries[0]["submit_succeeded"] is True
    assert entries[0]["tx_hash"] == "0xabc"
    assert entries[1]["source_status"] == "DRY_RUN_ONLY"
    assert entries[1]["submit_attempted"] is False
    assert entries[1]["submit_succeeded"] is False
    assert history_manifest["latest_snapshot_id"] == entries[1]["snapshot_id"]

    serialized_history = history_manifest_path.read_text(encoding="utf-8").lower()
    assert "anvianta_keeta_seed" not in serialized_history
    assert '"private_key":' not in serialized_history
    assert "i_understand_this_writes_to_testnet" not in serialized_history


def test_mocked_submit_timeout_produces_submit_timeout_artifact_and_history(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", "I_UNDERSTAND_THIS_WRITES_TO_TESTNET")
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "ab" * 32)
    preflight, wiring = _upstream()
    ready_preflight = preflight.model_copy(
        update={"status": preflight.status.model_copy(update={"status": "READY_FOR_MANUAL_TESTNET_ATTEMPT"})}
    )

    def _submitter() -> dict[str, object]:
        raise TimeoutError("Keeta bridge submit:testnet timed out after 120.0s; ANVIANTA_KEETA_SEED=should-not-leak")

    result = run_keeta_testnet_manual_submit_executor(
        preflight_snapshot=ready_preflight,
        payload_wiring=wiring,
        attempt_submit=True,
        submitter=_submitter,
    )

    assert result.status.status == "SUBMIT_TIMEOUT"
    assert result.status.submit_attempted is True
    assert result.status.submit_succeeded is False
    assert result.status.submit_failed is True
    assert result.receipt.tx_hash is None
    assert result.receipt.error_summary is not None
    assert "timed out" in result.receipt.error_summary.lower()
    assert "anvianta_keeta_seed" not in result.receipt.error_summary.lower()

    history_dir = tmp_path / "history"
    history_manifest_path = history_dir / "submit_history_manifest.json"
    built = export_keeta_testnet_manual_submit_result(
        result=result,
        result_path=tmp_path / "keeta_testnet_manual_submit_result.json",
        manifest_path=tmp_path / "keeta_testnet_manual_submit_manifest.json",
        history_dir=history_dir,
        history_manifest_path=history_manifest_path,
    )
    assert built.result.status.status == "SUBMIT_TIMEOUT"
    history_manifest = json.loads(history_manifest_path.read_text(encoding="utf-8"))
    assert len(history_manifest["entries"]) == 1
    entry = history_manifest["entries"][0]
    assert entry["source_status"] == "SUBMIT_TIMEOUT"
    assert entry["submit_attempted"] is True
    assert entry["submit_succeeded"] is False
    assert entry["tx_hash"] is None


def test_interrupted_submit_produces_bounded_interrupted_result(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_KEETA_TESTNET_NETWORK", "testnet")
    monkeypatch.setenv("ANVIANTA_KEETA_SET_INFO_CONFIRM", "I_UNDERSTAND_THIS_WRITES_TO_TESTNET")
    monkeypatch.setenv("ANVIANTA_KEETA_SEED", "ab" * 32)
    preflight, wiring = _upstream()
    ready_preflight = preflight.model_copy(
        update={"status": preflight.status.model_copy(update={"status": "READY_FOR_MANUAL_TESTNET_ATTEMPT"})}
    )

    def _submitter() -> dict[str, object]:
        raise KeyboardInterrupt()

    result = run_keeta_testnet_manual_submit_executor(
        preflight_snapshot=ready_preflight,
        payload_wiring=wiring,
        attempt_submit=True,
        submitter=_submitter,
    )
    assert result.status.status == "SUBMIT_INTERRUPTED"
    assert result.status.submit_attempted is True
    assert result.status.submit_succeeded is False
    assert result.status.submit_failed is True
    assert result.receipt.tx_hash is None
    assert result.receipt.error_summary is not None
    assert len(result.receipt.error_summary) <= 500

    built = export_keeta_testnet_manual_submit_result(
        result=result,
        result_path=tmp_path / "keeta_testnet_manual_submit_result.json",
        manifest_path=tmp_path / "keeta_testnet_manual_submit_manifest.json",
        history_dir=tmp_path / "history",
        history_manifest_path=tmp_path / "history" / "submit_history_manifest.json",
    )
    serialized = json.dumps(
        {"result": built.result.model_dump(mode="json"), "manifest": built.manifest.model_dump(mode="json")}
    ).lower()
    assert "anvianta_keeta_seed" not in serialized
    assert '"private_key":' not in serialized


def test_tests_do_not_perform_network_calls(monkeypatch) -> None:
    monkeypatch.setattr(socket, "create_connection", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("network")))
    preflight, wiring = _upstream()
    result = run_keeta_testnet_manual_submit_executor(
        preflight_snapshot=preflight,
        payload_wiring=wiring,
        attempt_submit=False,
        generated_at=datetime(2026, 5, 9, 1, 40, 0, tzinfo=UTC),
    )
    assert result.status.status == "DRY_RUN_ONLY"
