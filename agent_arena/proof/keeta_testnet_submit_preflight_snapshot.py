from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.keeta_set_info_account_info_fixture_v1 import KeetaSetInfoAccountInfoFixtureV1
from agent_arena.contracts.keeta_set_info_sdk_call_shape_v1 import KeetaSetInfoSdkCallShapeV1
from agent_arena.contracts.keeta_testnet_submit_payload_wiring_v1 import KeetaTestnetSubmitPayloadWiringV1
from agent_arena.contracts.keeta_testnet_submit_preflight_snapshot_v1 import (
    KeetaTestnetSubmitPreflightBuildResultV1,
    KeetaTestnetSubmitPreflightCheckV1,
    KeetaTestnetSubmitPreflightEnvGateSummaryV1,
    KeetaTestnetSubmitPreflightManifestV1,
    KeetaTestnetSubmitPreflightSnapshotV1,
    KeetaTestnetSubmitPreflightStatusV1,
)
from agent_arena.contracts.keeta_testnet_submit_runbook_v1 import (
    KeetaTestnetSubmitRunbookManifestV1,
    KeetaTestnetSubmitRunbookV1,
)
from agent_arena.contracts.keeta_testnet_submit_sandbox_v1 import KeetaTestnetSubmitSandboxResultV1
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.keeta_testnet_submit_sandbox import ENV_CONFIRM, ENV_NETWORK, ENV_SUBMIT_ENABLED


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEETA_TESTNET_SUBMIT_PREFLIGHT_SNAPSHOT_PATH = (
    ROOT
    / "artifacts"
    / "keeta_testnet_submit_preflight_snapshot"
    / "keeta_testnet_submit_preflight_snapshot.json"
)
DEFAULT_KEETA_TESTNET_SUBMIT_PREFLIGHT_MANIFEST_PATH = (
    ROOT
    / "artifacts"
    / "keeta_testnet_submit_preflight_snapshot"
    / "keeta_testnet_submit_preflight_snapshot_manifest.json"
)
PLACEHOLDER_STATUS = "PLACEHOLDER_ONLY"
FORBIDDEN_SECRET_MARKERS = (
    "anvianta_keeta_seed=",
    "\"private_key\":",
    "\"secret_key\":",
    "\"wallet_seed\":",
    "\"mnemonic\":",
    "\"passphrase\":",
    "-----begin private key-----",
)
FORBIDDEN_ENV_VALUE_MARKERS = (
    "anvianta_keeta_testnet_submit_enabled=true",
    "anvianta_keeta_testnet_network=testnet",
    "i_understand_this_writes_to_testnet",
)


def _canonical_json_text(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _size_bytes(obj: Any) -> int:
    return len(_canonical_json_text(obj).encode("utf-8"))


def _contains_marker(obj: Any, markers: tuple[str, ...]) -> bool:
    lowered_markers = tuple(marker.lower() for marker in markers)

    def _walk(value: Any) -> bool:
        if isinstance(value, str):
            text = value.lower()
            return any(marker in text for marker in lowered_markers)
        if isinstance(value, dict):
            return any(_walk(item) for item in value.values())
        if isinstance(value, list):
            return any(_walk(item) for item in value)
        return False

    return _walk(obj)


def _compute_preflight_snapshot_hash(snapshot: KeetaTestnetSubmitPreflightSnapshotV1) -> str:
    material = snapshot.model_dump(mode="json")
    material["preflight_snapshot_hash"] = None
    return canonical_json_hash(material)


def _gate_names() -> list[str]:
    return [ENV_SUBMIT_ENABLED, ENV_NETWORK, ENV_CONFIRM]


def _env_gate_summary(env_gate_overrides: dict[str, bool] | None = None) -> KeetaTestnetSubmitPreflightEnvGateSummaryV1:
    names = _gate_names()
    if env_gate_overrides is None:
        states = {
            ENV_SUBMIT_ENABLED: os.environ.get(ENV_SUBMIT_ENABLED) == "true",
            ENV_NETWORK: os.environ.get(ENV_NETWORK) == "testnet",
            ENV_CONFIRM: os.environ.get(ENV_CONFIRM) == "I_UNDERSTAND_THIS_WRITES_TO_TESTNET",
        }
    else:
        states = {name: bool(env_gate_overrides.get(name, False)) for name in names}
    return KeetaTestnetSubmitPreflightEnvGateSummaryV1(
        gate_names=names,
        gate_states=states,
        all_true=all(states.values()),
    )


def _check(
    *,
    check_id: str,
    passed: bool,
    message_ok: str,
    message_fail: str,
    severity: str = "ERROR",
    details: dict[str, Any] | None = None,
) -> KeetaTestnetSubmitPreflightCheckV1:
    return KeetaTestnetSubmitPreflightCheckV1(
        check_id=check_id,
        passed=passed,
        severity=severity,  # type: ignore[arg-type]
        message=message_ok if passed else message_fail,
        details=details or {},
    )


def _is_sha256(value: str) -> bool:
    return isinstance(value, str) and value.startswith("sha256:") and len(value) >= 16


def _has_placeholder_status(*statuses: str) -> bool:
    return any(status == PLACEHOLDER_STATUS for status in statuses)


def _default_run_unexpected_events(
    *,
    runbook: KeetaTestnetSubmitRunbookV1,
    sandbox_result: KeetaTestnetSubmitSandboxResultV1,
) -> list[str]:
    events: list[str] = []
    if sandbox_result.status.submit_attempted:
        events.append("default_run_attempted_submit")
    if not runbook.no_network_call_performed:
        events.append("default_run_performed_network_call")
    if (not runbook.no_blockchain_write_performed) or (sandbox_result.receipt.tx_hash is not None):
        events.append("default_run_performed_blockchain_write")
    if (not runbook.no_private_key_handling) or (not sandbox_result.no_private_key_stored):
        events.append("default_run_private_key_handling_unexpected")
    return events


def build_keeta_testnet_submit_preflight_snapshot(
    *,
    runbook: KeetaTestnetSubmitRunbookV1,
    runbook_manifest: KeetaTestnetSubmitRunbookManifestV1,
    sandbox_result: KeetaTestnetSubmitSandboxResultV1,
    sdk_call_shape: KeetaSetInfoSdkCallShapeV1,
    account_info_fixture: KeetaSetInfoAccountInfoFixtureV1,
    payload_wiring: KeetaTestnetSubmitPayloadWiringV1,
    generated_at: datetime | None = None,
    env_gate_overrides: dict[str, bool] | None = None,
) -> KeetaTestnetSubmitPreflightSnapshotV1:
    ts = (generated_at or runbook.generated_at).astimezone(UTC).replace(microsecond=0)
    env_gates = _env_gate_summary(env_gate_overrides=env_gate_overrides)

    checks: list[KeetaTestnetSubmitPreflightCheckV1] = []
    checks.append(
        _check(
            check_id="runbook_hash_present",
            passed=_is_sha256(runbook.runbook_hash) and _is_sha256(runbook_manifest.manifest_hash),
            message_ok="Runbook and runbook manifest hashes are present.",
            message_fail="Runbook or runbook manifest hash is missing/invalid.",
        )
    )
    checks.append(
        _check(
            check_id="sandbox_artifact_valid",
            passed=_is_sha256(sandbox_result.sandbox_hash),
            message_ok="Sandbox hash is present.",
            message_fail="Sandbox hash is missing/invalid.",
            details={"sandbox_status": sandbox_result.status.status},
        )
    )
    checks.append(
        _check(
            check_id="sdk_call_shape_artifact_valid",
            passed=_is_sha256(sdk_call_shape.call_shape_hash),
            message_ok="SDK call-shape hash is present.",
            message_fail="SDK call-shape hash is missing/invalid.",
            details={"sdk_call_shape_status": sdk_call_shape.status.status},
        )
    )
    checks.append(
        _check(
            check_id="account_info_fixture_artifact_valid",
            passed=_is_sha256(account_info_fixture.fixture_hash),
            message_ok="AccountInfo fixture hash is present.",
            message_fail="AccountInfo fixture hash is missing/invalid.",
            details={"account_info_fixture_status": account_info_fixture.status.status},
        )
    )
    payload_wiring_valid = (
        _is_sha256(payload_wiring.wiring_hash)
        and payload_wiring.status.valid
        and payload_wiring.status.status == "WIRED_DRY_RUN_READY"
    )
    checks.append(
        _check(
            check_id="payload_wiring_valid",
            passed=payload_wiring_valid,
            message_ok="Payload wiring is valid and dry-run ready.",
            message_fail="Payload wiring is invalid or not dry-run ready.",
            details={"payload_wiring_status": payload_wiring.status.status},
        )
    )
    checks.append(
        _check(
            check_id="selected_candidate_metadata_string",
            passed=(
                runbook.selected_payload_candidate_type == "METADATA_STRING"
                and payload_wiring.selected_candidate_type == "METADATA_STRING"
            ),
            message_ok="Selected candidate is METADATA_STRING.",
            message_fail="Selected candidate is not METADATA_STRING.",
        )
    )
    checks.append(
        _check(
            check_id="expected_sdk_method_set_info",
            passed=(runbook.expected_sdk_method == "UserClient.setInfo" and payload_wiring.method == "UserClient.setInfo"),
            message_ok="Expected SDK method is UserClient.setInfo.",
            message_fail="Expected SDK method mismatch.",
        )
    )
    checks.append(
        _check(
            check_id="env_gates_known",
            passed=set(env_gates.gate_states.keys()) == set(env_gates.gate_names),
            message_ok="Env gate names and booleans are present.",
            message_fail="Env gate names/booleans are inconsistent.",
            severity="WARNING",
        )
    )
    checks.append(
        _check(
            check_id="runbook_manual_checks_non_failed",
            passed=all(check.status != "FAILED_FROM_ARTIFACT" for check in runbook.required_manual_checks),
            message_ok="Runbook artifact-derived checks are non-failed.",
            message_fail="Runbook has FAILED_FROM_ARTIFACT preflight checks.",
        )
    )
    checks.append(
        _check(
            check_id="runbook_no_submit_confirmed",
            passed=(
                runbook.no_submit_performed
                and runbook.no_network_call_performed
                and runbook.no_blockchain_write_performed
                and runbook.no_private_key_handling
            ),
            message_ok="Runbook confirms no-submit/no-network/no-write/no-private-key handling.",
            message_fail="Runbook no-submit confirmations are not all true.",
        )
    )

    placeholder_only = _has_placeholder_status(
        sandbox_result.status.status,
        sdk_call_shape.status.status,
        account_info_fixture.status.status,
        payload_wiring.status.status,
    )

    critical_stop_failures = []
    if runbook.selected_payload_candidate_type != "METADATA_STRING" or payload_wiring.selected_candidate_type != "METADATA_STRING":
        critical_stop_failures.append("stop_candidate_not_metadata_string")
    if runbook.expected_sdk_method != "UserClient.setInfo" or payload_wiring.method != "UserClient.setInfo":
        critical_stop_failures.append("stop_sdk_method_mismatch")
    default_run_unexpected_events = _default_run_unexpected_events(runbook=runbook, sandbox_result=sandbox_result)
    if default_run_unexpected_events:
        critical_stop_failures.append("stop_dry_run_unexpected")

    hard_invalid = any(
        not check.passed and check.check_id
        in {
            "runbook_hash_present",
            "sandbox_artifact_valid",
            "sdk_call_shape_artifact_valid",
            "account_info_fixture_artifact_valid",
        }
        for check in checks
    )
    runbook_checks_valid = all(
        check.passed for check in checks if check.check_id in {"runbook_manual_checks_non_failed", "runbook_no_submit_confirmed"}
    )
    all_core_valid = all(
        check.passed
        for check in checks
        if check.check_id
        in {
            "runbook_hash_present",
            "sandbox_artifact_valid",
            "sdk_call_shape_artifact_valid",
            "account_info_fixture_artifact_valid",
            "payload_wiring_valid",
            "selected_candidate_metadata_string",
            "expected_sdk_method_set_info",
            "runbook_manual_checks_non_failed",
            "runbook_no_submit_confirmed",
        }
    )

    errors: list[str] = []
    warnings: list[str] = []
    for check in checks:
        if check.passed:
            continue
        if check.severity == "WARNING":
            warnings.append(f"{check.check_id}: {check.message}")
        else:
            errors.append(f"{check.check_id}: {check.message}")

    if hard_invalid:
        status_value = "NOT_READY"
    elif placeholder_only:
        status_value = "PLACEHOLDER_ONLY"
    elif not payload_wiring_valid or critical_stop_failures:
        status_value = "BLOCKED"
    elif all_core_valid and runbook_checks_valid:
        status_value = "READY_FOR_MANUAL_TESTNET_ATTEMPT"
    else:
        status_value = "NOT_READY"

    if status_value == "READY_FOR_MANUAL_TESTNET_ATTEMPT" and not env_gates.all_true:
        warnings.append(
            "Env gates are not all true; preflight is structurally ready but guarded manual executor will block submit-attempt path until env gates pass."
        )
    if status_value == "BLOCKED" and critical_stop_failures:
        errors.append(f"Critical stop conditions failed: {', '.join(sorted(set(critical_stop_failures)))}")

    stop_conditions_summary = {
        "total": len(runbook.stop_conditions),
        "critical_failures": sorted(set(critical_stop_failures)),
        "env_gate_missing": not env_gates.all_true,
        "payload_wiring_valid": payload_wiring_valid,
        "default_run_unexpected_events": default_run_unexpected_events,
    }

    status = KeetaTestnetSubmitPreflightStatusV1(
        status=status_value,  # type: ignore[arg-type]
        valid=(status_value in {"READY_FOR_MANUAL_REVIEW", "READY_FOR_MANUAL_TESTNET_ATTEMPT"}),
        blocked=(status_value == "BLOCKED"),
        ready_for_manual_review=(status_value == "READY_FOR_MANUAL_REVIEW"),
        ready_for_manual_testnet_attempt=(status_value == "READY_FOR_MANUAL_TESTNET_ATTEMPT"),
        not_ready=(status_value == "NOT_READY"),
        placeholder_only=(status_value == "PLACEHOLDER_ONLY"),
        checks=checks,
        errors=list(dict.fromkeys(errors)),
        warnings=list(dict.fromkeys(warnings)),
    )

    snapshot = KeetaTestnetSubmitPreflightSnapshotV1(
        generated_at=ts,
        runbook_hash=runbook.runbook_hash,
        runbook_manifest_hash=runbook_manifest.manifest_hash,
        sandbox_hash=sandbox_result.sandbox_hash,
        sandbox_status=sandbox_result.status.status,
        sdk_call_shape_hash=sdk_call_shape.call_shape_hash,
        sdk_call_shape_status=sdk_call_shape.status.status,
        account_info_fixture_hash=account_info_fixture.fixture_hash,
        account_info_fixture_status=account_info_fixture.status.status,
        payload_wiring_hash=payload_wiring.wiring_hash,
        payload_wiring_status=payload_wiring.status.status,
        selected_payload_candidate_id=runbook.selected_payload_candidate_id,
        env_gates=env_gates,
        stop_conditions_summary=stop_conditions_summary,
        readiness_classification=status.status,
        no_submit_confirmation={
            "no_submit_performed": runbook.no_submit_performed,
            "no_network_call_performed": runbook.no_network_call_performed,
            "no_blockchain_write_performed": runbook.no_blockchain_write_performed,
            "no_private_key_handling": runbook.no_private_key_handling,
        },
        status=status,
        preflight_snapshot_hash="sha256:pending",
    )
    snapshot.preflight_snapshot_hash = _compute_preflight_snapshot_hash(snapshot)
    return snapshot


def validate_keeta_testnet_submit_preflight_snapshot(
    *,
    snapshot: KeetaTestnetSubmitPreflightSnapshotV1,
) -> KeetaTestnetSubmitPreflightStatusV1:
    errors: list[str] = []
    warnings: list[str] = []
    checks = list(snapshot.status.checks)

    if snapshot.selected_payload_candidate_type != "METADATA_STRING":
        errors.append("selected_payload_candidate_type must be METADATA_STRING")
    if snapshot.expected_sdk_method != "UserClient.setInfo":
        errors.append("expected_sdk_method must be UserClient.setInfo")

    required_gates = set(_gate_names())
    if set(snapshot.env_gates.gate_names) != required_gates:
        errors.append("env gate names mismatch")
    if set(snapshot.env_gates.gate_states.keys()) != required_gates:
        errors.append("env gate boolean mapping must include all gate names")
    if not all(isinstance(value, bool) for value in snapshot.env_gates.gate_states.values()):
        errors.append("env gate states must be booleans only")

    if not _is_sha256(snapshot.runbook_hash):
        errors.append("runbook_hash invalid")
    if not _is_sha256(snapshot.runbook_manifest_hash):
        errors.append("runbook_manifest_hash invalid")
    if not _is_sha256(snapshot.sandbox_hash):
        errors.append("sandbox_hash invalid")
    if not _is_sha256(snapshot.sdk_call_shape_hash):
        errors.append("sdk_call_shape_hash invalid")
    if not _is_sha256(snapshot.account_info_fixture_hash):
        errors.append("account_info_fixture_hash invalid")
    if not _is_sha256(snapshot.payload_wiring_hash):
        errors.append("payload_wiring_hash invalid")

    if _contains_marker(snapshot.model_dump(mode="json"), FORBIDDEN_SECRET_MARKERS):
        errors.append("snapshot contains forbidden secret/private-key markers")
    if _contains_marker(snapshot.model_dump(mode="json"), FORBIDDEN_ENV_VALUE_MARKERS):
        errors.append("snapshot contains env gate values; only booleans and gate names are allowed")

    expected_hash = _compute_preflight_snapshot_hash(snapshot)
    if snapshot.preflight_snapshot_hash != expected_hash:
        errors.append("preflight_snapshot_hash mismatch")

    status = snapshot.status.status
    return KeetaTestnetSubmitPreflightStatusV1(
        status=status,
        valid=(len(errors) == 0 and status in {"READY_FOR_MANUAL_REVIEW", "READY_FOR_MANUAL_TESTNET_ATTEMPT"}),
        blocked=(status == "BLOCKED"),
        ready_for_manual_review=(status == "READY_FOR_MANUAL_REVIEW"),
        ready_for_manual_testnet_attempt=(status == "READY_FOR_MANUAL_TESTNET_ATTEMPT"),
        not_ready=(status == "NOT_READY"),
        placeholder_only=(status == "PLACEHOLDER_ONLY"),
        checks=checks,
        errors=errors,
        warnings=warnings,
    )


def build_keeta_testnet_submit_preflight_manifest(
    *,
    snapshot: KeetaTestnetSubmitPreflightSnapshotV1,
    preflight_snapshot_path: Path = DEFAULT_KEETA_TESTNET_SUBMIT_PREFLIGHT_SNAPSHOT_PATH,
    generated_at: datetime | None = None,
) -> KeetaTestnetSubmitPreflightManifestV1:
    ts = (generated_at or snapshot.generated_at).astimezone(UTC).replace(microsecond=0)
    snapshot_size_bytes = _size_bytes(snapshot.model_dump(mode="json"))
    manifest_material = {
        "schema_version": "agent_arena.keeta_testnet_submit_preflight_manifest.v1",
        "preflight_snapshot_path": str(preflight_snapshot_path),
        "preflight_snapshot_hash": snapshot.preflight_snapshot_hash,
        "preflight_snapshot_size_bytes": snapshot_size_bytes,
        "status": snapshot.status.status,
        "selected_payload_candidate_type": snapshot.selected_payload_candidate_type,
        "expected_sdk_method": snapshot.expected_sdk_method,
    }
    return KeetaTestnetSubmitPreflightManifestV1(
        generated_at=ts,
        preflight_snapshot_path=str(preflight_snapshot_path),
        preflight_snapshot_hash=snapshot.preflight_snapshot_hash,
        preflight_snapshot_size_bytes=snapshot_size_bytes,
        status=snapshot.status.status,
        selected_payload_candidate_type=snapshot.selected_payload_candidate_type,
        expected_sdk_method=snapshot.expected_sdk_method,
        manifest_hash=canonical_json_hash(manifest_material),
    )


def export_keeta_testnet_submit_preflight_snapshot(
    *,
    snapshot: KeetaTestnetSubmitPreflightSnapshotV1,
    preflight_snapshot_path: Path = DEFAULT_KEETA_TESTNET_SUBMIT_PREFLIGHT_SNAPSHOT_PATH,
    manifest_path: Path = DEFAULT_KEETA_TESTNET_SUBMIT_PREFLIGHT_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> KeetaTestnetSubmitPreflightBuildResultV1:
    validation = validate_keeta_testnet_submit_preflight_snapshot(snapshot=snapshot)
    manifest = build_keeta_testnet_submit_preflight_manifest(
        snapshot=snapshot,
        preflight_snapshot_path=preflight_snapshot_path,
        generated_at=generated_at,
    )

    preflight_snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    preflight_snapshot_path.write_text(
        json.dumps(snapshot.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return KeetaTestnetSubmitPreflightBuildResultV1(
        snapshot=snapshot,
        validation=validation,
        manifest=manifest,
    )
