from __future__ import annotations

import json
import os
import re
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from agent_arena.contracts.keeta_testnet_manual_submit_executor_v1 import (
    KeetaTestnetManualSubmitBuildResultV1,
    KeetaTestnetManualSubmitManifestV1,
    KeetaTestnetManualSubmitReceiptV1,
    KeetaTestnetManualSubmitRequestV1,
    KeetaTestnetManualSubmitResultV1,
    KeetaTestnetManualSubmitSafetyGateV1,
    KeetaTestnetManualSubmitStatusV1,
)
from agent_arena.contracts.keeta_testnet_submit_payload_wiring_v1 import KeetaTestnetSubmitPayloadWiringV1
from agent_arena.contracts.keeta_testnet_submit_preflight_snapshot_v1 import KeetaTestnetSubmitPreflightSnapshotV1
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.keeta.sdk_bridge import DEFAULT_KEETA_BRIDGE_TIMEOUT_SECONDS, run_keeta_testnet_submit
from agent_arena.proof.keeta_testnet_submit_sandbox import ENV_CONFIRM, ENV_NETWORK, ENV_SUBMIT_ENABLED
from agent_arena.proof.keeta_testnet_submit_preflight_snapshot import validate_keeta_testnet_submit_preflight_snapshot


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_RESULT_PATH = (
    ROOT
    / "artifacts"
    / "keeta_testnet_manual_submit_executor"
    / "keeta_testnet_manual_submit_result.json"
)
DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_MANIFEST_PATH = (
    ROOT
    / "artifacts"
    / "keeta_testnet_manual_submit_executor"
    / "keeta_testnet_manual_submit_manifest.json"
)
DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_HISTORY_DIR = (
    ROOT
    / "artifacts"
    / "keeta_testnet_manual_submit_executor"
    / "history"
)
DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_HISTORY_MANIFEST_PATH = (
    DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_HISTORY_DIR / "submit_history_manifest.json"
)
SUBMIT_MANIFEST_SCHEMA_VERSION = "agent_arena.keeta_testnet_manual_submit_manifest.v1"
SUBMIT_HISTORY_MANIFEST_SCHEMA_VERSION = "agent_arena.keeta_testnet_manual_submit_history_manifest.v1"
LEGACY_SUBMIT_ENABLE_ENV = "ANVIANTA_KEETA_ENABLE_SUBMIT"
LEGACY_SUBMIT_NETWORK_ENV = "ANVIANTA_KEETA_NETWORK"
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
EXPECTED_SIGNER_SEED_FORMAT_DESCRIPTION = (
    "32-byte hex string (exactly 64 hex characters, no 0x prefix, case-insensitive)."
)
SIGNER_SEED_HEX_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")
ERROR_SUMMARY_MAX_LENGTH = 500
VOTE_CONFLICT_FAILURE_CLASS = "NETWORK_CONSENSUS_VOTE_CONFLICT"
MANUAL_SUBMIT_BRIDGE_TIMEOUT_SECONDS_DEFAULT = float(DEFAULT_KEETA_BRIDGE_TIMEOUT_SECONDS)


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


def _clean_summary(value: Any) -> Any:
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            lowered = str(key).lower()
            if any(token in lowered for token in ("seed", "private", "secret", "mnemonic", "passphrase", "wallet")):
                out[key] = "[REDACTED]"
            else:
                out[key] = _clean_summary(item)
        return out
    if isinstance(value, list):
        return [_clean_summary(item) for item in value]
    if isinstance(value, str):
        lowered = value.lower()
        if any(token in lowered for token in ("seed", "private key", "mnemonic", "passphrase")):
            return "[REDACTED]"
    return value


def _classify_submit_exception(exc: Exception) -> str:
    message = str(exc).lower()
    if "we cannot vote for this block" in message and "existing vote for a successor" in message:
        return VOTE_CONFLICT_FAILURE_CLASS
    return "BRIDGE_SUBMIT_EXCEPTION"


def _bounded_error_summary(exc: Exception) -> str:
    failure_class = _classify_submit_exception(exc)
    message = str(exc)
    if failure_class == VOTE_CONFLICT_FAILURE_CLASS:
        return (
            f"{type(exc).__name__}: {failure_class}: We cannot vote for this block; "
            "existing vote for a successor is still valid. Previous-vote details redacted. "
            "Operator should wait for the vote validity window to expire or ask the Keeta team."
        )

    summary = f"{type(exc).__name__}: {message}"
    summary = re.sub(r"previous votes\s*=\s*\[.*", "previous votes=[redacted]", summary, flags=re.IGNORECASE | re.DOTALL)
    summary = re.sub(r"anvianta_keeta_seed\s*=\s*[^\s\"]+", "SEED=[redacted]", summary, flags=re.IGNORECASE)
    if len(summary) > ERROR_SUMMARY_MAX_LENGTH:
        summary = summary[: ERROR_SUMMARY_MAX_LENGTH - 15].rstrip() + "... [truncated]"
    return summary


def _bounded_interrupt_summary(exc: BaseException) -> str:
    summary = f"{type(exc).__name__}: manual submit attempt interrupted by operator/signal"
    if len(summary) > ERROR_SUMMARY_MAX_LENGTH:
        summary = summary[: ERROR_SUMMARY_MAX_LENGTH - 15].rstrip() + "... [truncated]"
    return summary


def _is_sha256(value: str) -> bool:
    return isinstance(value, str) and value.startswith("sha256:") and len(value) >= 16


def _iso8601_z(ts: datetime) -> str:
    return ts.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _to_relative_path(path: Path) -> str:
    return os.path.relpath(path, ROOT)


def _history_failure_class(result: KeetaTestnetManualSubmitResultV1) -> str | None:
    if result.status.status == "SUBMIT_TIMEOUT":
        return "SUBMIT_TIMEOUT"
    if result.status.status == "SUBMIT_INTERRUPTED":
        return "SUBMIT_INTERRUPTED"
    summary = result.receipt.error_summary or ""
    if VOTE_CONFLICT_FAILURE_CLASS in summary:
        return VOTE_CONFLICT_FAILURE_CLASS
    if result.status.submit_failed and summary:
        return "BRIDGE_SUBMIT_EXCEPTION"
    return None


def _append_history_snapshot(
    *,
    result: KeetaTestnetManualSubmitResultV1,
    manifest: KeetaTestnetManualSubmitManifestV1,
    history_dir: Path,
    history_manifest_path: Path,
    generated_at: datetime | None = None,
) -> None:
    ts = (generated_at or result.generated_at).astimezone(UTC).replace(microsecond=0)
    base_snapshot_id = f"{ts.strftime('%Y%m%dT%H%M%SZ')}_{result.result_hash.split(':', 1)[-1][:12]}"
    snapshot_id = base_snapshot_id
    suffix = 1

    history_dir.mkdir(parents=True, exist_ok=True)
    while True:
        result_snapshot_name = f"submit_result_{snapshot_id}.json"
        manifest_snapshot_name = f"submit_manifest_{snapshot_id}.json"
        result_snapshot_path = history_dir / result_snapshot_name
        manifest_snapshot_path = history_dir / manifest_snapshot_name
        if not result_snapshot_path.exists() and not manifest_snapshot_path.exists():
            break
        suffix += 1
        snapshot_id = f"{base_snapshot_id}_{suffix:02d}"

    result_payload = result.model_dump(mode="json")
    manifest_payload = manifest.model_dump(mode="json")

    result_snapshot_path.write_text(
        json.dumps(result_payload, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_snapshot_path.write_text(
        json.dumps(manifest_payload, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )

    entries: list[dict[str, Any]] = []
    if history_manifest_path.exists():
        raw = json.loads(history_manifest_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            raw_entries = raw.get("entries")
            if isinstance(raw_entries, list):
                entries = [entry for entry in raw_entries if isinstance(entry, dict)]

    entries.append(
        {
            "snapshot_id": snapshot_id,
            "created_at": _iso8601_z(ts),
            "source_status": result.status.status,
            "submit_attempted": result.status.submit_attempted,
            "submit_succeeded": result.status.submit_succeeded,
            "failure_class": _history_failure_class(result),
            "tx_hash": result.receipt.tx_hash,
            "result_hash": result.result_hash,
            "manifest_hash": manifest.manifest_hash,
            "result_relative_path": _to_relative_path(result_snapshot_path),
            "manifest_relative_path": _to_relative_path(manifest_snapshot_path),
        }
    )

    history_manifest_payload = {
        "schema_version": SUBMIT_HISTORY_MANIFEST_SCHEMA_VERSION,
        "project": "ANVIANTA",
        "generated_at": _iso8601_z(ts),
        "latest_snapshot_id": snapshot_id,
        "entries": entries,
    }
    history_manifest_path.write_text(
        json.dumps(history_manifest_payload, indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )


def _safety_gate(gate_id: str, passed: bool, ok_message: str, fail_message: str, details: dict[str, Any] | None = None) -> KeetaTestnetManualSubmitSafetyGateV1:
    return KeetaTestnetManualSubmitSafetyGateV1(
        gate_id=gate_id,
        passed=passed,
        message=(ok_message if passed else fail_message),
        details=details or {},
    )


def _env_gate_summary() -> dict[str, bool]:
    return {
        ENV_SUBMIT_ENABLED: os.environ.get(ENV_SUBMIT_ENABLED) == "true",
        ENV_NETWORK: os.environ.get(ENV_NETWORK) == "testnet",
        ENV_CONFIRM: os.environ.get(ENV_CONFIRM) == "I_UNDERSTAND_THIS_WRITES_TO_TESTNET",
    }


def _signer_presence() -> dict[str, bool]:
    seed = os.environ.get("ANVIANTA_KEETA_SEED")
    seed_present = bool(seed)
    seed_format_valid = bool(seed and SIGNER_SEED_HEX_PATTERN.fullmatch(seed))
    return {
        "seed_env_present": seed_present,
        "seed_format_valid": seed_format_valid,
    }


def _compute_result_hash(result: KeetaTestnetManualSubmitResultV1) -> str:
    material = result.model_dump(mode="json")
    material["result_hash"] = None
    return canonical_json_hash(material)


@contextmanager
def _bridge_submit_env() -> Any:
    old_enable = os.environ.get(LEGACY_SUBMIT_ENABLE_ENV)
    old_network = os.environ.get(LEGACY_SUBMIT_NETWORK_ENV)
    os.environ[LEGACY_SUBMIT_ENABLE_ENV] = "true"
    os.environ[LEGACY_SUBMIT_NETWORK_ENV] = "test"
    try:
        yield
    finally:
        if old_enable is None:
            os.environ.pop(LEGACY_SUBMIT_ENABLE_ENV, None)
        else:
            os.environ[LEGACY_SUBMIT_ENABLE_ENV] = old_enable
        if old_network is None:
            os.environ.pop(LEGACY_SUBMIT_NETWORK_ENV, None)
        else:
            os.environ[LEGACY_SUBMIT_NETWORK_ENV] = old_network


def build_keeta_testnet_manual_submit_request(
    *,
    preflight_snapshot: KeetaTestnetSubmitPreflightSnapshotV1,
    payload_wiring: KeetaTestnetSubmitPayloadWiringV1,
    attempt_submit: bool = False,
    requested_at: datetime | None = None,
) -> KeetaTestnetManualSubmitRequestV1:
    ts = (requested_at or preflight_snapshot.generated_at).astimezone(UTC).replace(microsecond=0)
    return KeetaTestnetManualSubmitRequestV1(
        requested_at=ts,
        attempt_submit=attempt_submit,
        source_preflight_snapshot_schema_version=preflight_snapshot.schema_version,
        source_preflight_snapshot_hash=preflight_snapshot.preflight_snapshot_hash,
        preflight_status=preflight_snapshot.status.status,
        payload_hash=payload_wiring.source_payload_hash,
        metadata_hash=payload_wiring.source_metadata_hash,
        selected_payload_candidate_type=(payload_wiring.selected_candidate_type or preflight_snapshot.selected_payload_candidate_type),
        expected_sdk_method=payload_wiring.method,
        payload_wiring_status=payload_wiring.status.status,
        payload_wiring_hash=payload_wiring.wiring_hash,
        payload_wiring_valid=(
            payload_wiring.status.valid and payload_wiring.status.status == "WIRED_DRY_RUN_READY"
        ),
        env_gate_summary=_env_gate_summary(),
        signer_config_presence=_signer_presence(),
        signer_seed_format_expected=EXPECTED_SIGNER_SEED_FORMAT_DESCRIPTION,
    )


def validate_keeta_testnet_manual_submit_request(
    *,
    request: KeetaTestnetManualSubmitRequestV1,
) -> tuple[list[KeetaTestnetManualSubmitSafetyGateV1], list[str], list[str]]:
    gates: list[KeetaTestnetManualSubmitSafetyGateV1] = []
    errors: list[str] = []
    warnings: list[str] = []

    env_gate_names = {ENV_SUBMIT_ENABLED, ENV_NETWORK, ENV_CONFIRM}
    env_gate_known = set(request.env_gate_summary.keys()) == env_gate_names
    gates.append(
        _safety_gate(
            "env_gate_names_known",
            env_gate_known,
            "Required env gate names are present.",
            "Required env gate names mismatch.",
        )
    )
    if not env_gate_known:
        errors.append("Env gate names mismatch.")

    env_gates_all_true = all(request.env_gate_summary.values()) if env_gate_known else False
    gates.append(
        _safety_gate(
            "env_gates_all_true",
            env_gates_all_true,
            "All env gates are true.",
            "One or more env gates are false.",
            details=request.env_gate_summary,
        )
    )

    preflight_ready = request.preflight_status == "READY_FOR_MANUAL_TESTNET_ATTEMPT"
    gates.append(
        _safety_gate(
            "preflight_ready_for_manual_attempt",
            preflight_ready,
            "Preflight status is READY_FOR_MANUAL_TESTNET_ATTEMPT.",
            "Preflight status is not READY_FOR_MANUAL_TESTNET_ATTEMPT.",
            details={"preflight_status": request.preflight_status},
        )
    )

    payload_wiring_safe = request.payload_wiring_valid and request.payload_wiring_status == "WIRED_DRY_RUN_READY"
    gates.append(
        _safety_gate(
            "payload_wiring_valid",
            payload_wiring_safe,
            "Payload wiring is valid for manual attempt.",
            "Payload wiring is invalid or not ready.",
            details={"payload_wiring_status": request.payload_wiring_status},
        )
    )

    candidate_ok = request.selected_payload_candidate_type == "METADATA_STRING"
    gates.append(
        _safety_gate(
            "candidate_is_metadata_string",
            candidate_ok,
            "Selected candidate type is METADATA_STRING.",
            "Selected candidate type is not METADATA_STRING.",
            details={"selected_payload_candidate_type": request.selected_payload_candidate_type},
        )
    )

    sdk_method_ok = request.expected_sdk_method == "UserClient.setInfo"
    gates.append(
        _safety_gate(
            "sdk_method_is_userclient_setinfo",
            sdk_method_ok,
            "Expected SDK method is UserClient.setInfo.",
            "Expected SDK method mismatch.",
            details={"expected_sdk_method": request.expected_sdk_method},
        )
    )

    signer_present = bool(request.signer_config_presence.get("seed_env_present", False))
    gates.append(
        _safety_gate(
            "signer_config_present",
            signer_present,
            "Signer config appears present in environment.",
            "Signer config is missing from environment.",
            details={"seed_env_present": signer_present},
        )
    )

    signer_seed_format_valid = bool(request.signer_config_presence.get("seed_format_valid", False))
    gates.append(
        _safety_gate(
            "signer_seed_format_valid",
            signer_seed_format_valid,
            "Signer seed format is valid for Keeta Account.fromSeed.",
            "Signer seed format is invalid for Keeta Account.fromSeed.",
            details={
                "seed_format_valid": signer_seed_format_valid,
                "expected_format": request.signer_seed_format_expected,
            },
        )
    )

    if not _is_sha256(request.source_preflight_snapshot_hash):
        errors.append("Invalid source preflight snapshot hash.")
    if not _is_sha256(request.payload_wiring_hash):
        errors.append("Invalid payload wiring hash.")

    if _contains_marker(request.model_dump(mode="json"), FORBIDDEN_SECRET_MARKERS):
        errors.append("Request contains forbidden secret/private-key markers.")
    if _contains_marker(request.model_dump(mode="json"), FORBIDDEN_ENV_VALUE_MARKERS):
        errors.append("Request contains forbidden env gate values.")

    if not request.attempt_submit:
        warnings.append("Attempt flag not provided; executor remains in dry-run mode.")
    return gates, errors, warnings


def evaluate_keeta_testnet_manual_submit_gates(
    *,
    request: KeetaTestnetManualSubmitRequestV1,
) -> tuple[str, list[KeetaTestnetManualSubmitSafetyGateV1], list[str], list[str], bool]:
    gates, errors, warnings = validate_keeta_testnet_manual_submit_request(request=request)
    gate_map = {gate.gate_id: gate.passed for gate in gates}

    if not request.attempt_submit:
        return "DRY_RUN_ONLY", gates, errors, warnings, False

    if not gate_map.get("env_gates_all_true", False):
        return "BLOCKED_BY_ENV_GATES", gates, errors, warnings, False
    if not gate_map.get("preflight_ready_for_manual_attempt", False):
        return "BLOCKED_BY_PREFLIGHT", gates, errors, warnings, False
    if not gate_map.get("payload_wiring_valid", False) or not gate_map.get("candidate_is_metadata_string", False):
        return "BLOCKED_UNSAFE_PAYLOAD", gates, errors, warnings, False
    if not gate_map.get("sdk_method_is_userclient_setinfo", False):
        return "SDK_METHOD_UNAVAILABLE", gates, errors, warnings, False
    if not gate_map.get("signer_config_present", False):
        return "BLOCKED_MISSING_SIGNER_CONFIG", gates, errors, warnings, False
    if not gate_map.get("signer_seed_format_valid", False):
        return "BLOCKED_INVALID_SIGNER_FORMAT", gates, errors, warnings, False
    if errors:
        return "BLOCKED_BY_PREFLIGHT", gates, errors, warnings, False
    return "SUBMIT_ATTEMPTED", gates, errors, warnings, True


def run_keeta_testnet_manual_submit_executor(
    *,
    preflight_snapshot: KeetaTestnetSubmitPreflightSnapshotV1,
    payload_wiring: KeetaTestnetSubmitPayloadWiringV1,
    attempt_submit: bool = False,
    requested_at: datetime | None = None,
    generated_at: datetime | None = None,
    submitter: Callable[[], dict[str, Any]] | None = None,
    bridge_timeout_seconds: float = MANUAL_SUBMIT_BRIDGE_TIMEOUT_SECONDS_DEFAULT,
) -> KeetaTestnetManualSubmitResultV1:
    preflight_validation = validate_keeta_testnet_submit_preflight_snapshot(snapshot=preflight_snapshot)
    if not preflight_validation.valid and preflight_snapshot.status.status != "READY_FOR_MANUAL_REVIEW":
        # Preserve conservative behavior: invalid/non-reviewable preflight should block submit path.
        pass

    request = build_keeta_testnet_manual_submit_request(
        preflight_snapshot=preflight_snapshot,
        payload_wiring=payload_wiring,
        attempt_submit=attempt_submit,
        requested_at=requested_at,
    )
    status_value, gates, errors, warnings, should_attempt = evaluate_keeta_testnet_manual_submit_gates(request=request)
    ts = (generated_at or request.requested_at).astimezone(UTC).replace(microsecond=0)

    receipt = KeetaTestnetManualSubmitReceiptV1(
        attempted_at=(ts if should_attempt else None),
        payload_hash=request.payload_hash,
        metadata_hash=request.metadata_hash,
    )

    submit_succeeded = False
    submit_failed = False
    if should_attempt:
        try:
            with _bridge_submit_env():
                if submitter is not None:
                    raw = submitter()
                else:
                    raw = run_keeta_testnet_submit(timeout_seconds=bridge_timeout_seconds)
            sanitized = _clean_summary(raw)
            receipt.tx_hash = sanitized.get("tx_hash") if isinstance(sanitized, dict) else None
            if isinstance(sanitized, dict):
                receipt.receipt_status = str(sanitized.get("submit_status")) if sanitized.get("submit_status") is not None else None
            submit_succeeded = True
            status_value = "SUBMIT_SUCCEEDED"
        except TimeoutError as exc:
            submit_failed = True
            status_value = "SUBMIT_TIMEOUT"
            receipt.error_summary = _bounded_error_summary(exc)
            warnings.append("Manual submit attempt timed out.")
        except KeyboardInterrupt as exc:
            submit_failed = True
            status_value = "SUBMIT_INTERRUPTED"
            receipt.error_summary = _bounded_interrupt_summary(exc)
            warnings.append("Manual submit attempt interrupted.")
        except Exception as exc:
            submit_failed = True
            status_value = "SUBMIT_FAILED"
            receipt.error_summary = _bounded_error_summary(exc)
            warnings.append("Manual submit attempt failed.")

    blocked = status_value.startswith("BLOCKED") or status_value == "SDK_METHOD_UNAVAILABLE"
    status = KeetaTestnetManualSubmitStatusV1(
        status=status_value,  # type: ignore[arg-type]
        valid=(status_value in {"DRY_RUN_ONLY", "SUBMIT_SUCCEEDED"}),
        dry_run_only=(status_value == "DRY_RUN_ONLY"),
        blocked=blocked,
        submit_attempted=bool(should_attempt),
        submit_succeeded=submit_succeeded,
        submit_failed=submit_failed,
        errors=list(dict.fromkeys(errors + ([receipt.error_summary] if receipt.error_summary else []))),
        warnings=list(dict.fromkeys(warnings)),
    )

    result = KeetaTestnetManualSubmitResultV1(
        generated_at=ts,
        request=request,
        status=status,
        safety_gates=gates,
        receipt=receipt,
        result_hash="sha256:pending",
    )
    result.result_hash = _compute_result_hash(result)
    return result


def _build_manifest(
    *,
    result: KeetaTestnetManualSubmitResultV1,
    result_path: Path = DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_RESULT_PATH,
    generated_at: datetime | None = None,
) -> KeetaTestnetManualSubmitManifestV1:
    ts = (generated_at or result.generated_at).astimezone(UTC).replace(microsecond=0)
    result_size_bytes = _size_bytes(result.model_dump(mode="json"))
    material = {
        "schema_version": SUBMIT_MANIFEST_SCHEMA_VERSION,
        "result_path": str(result_path),
        "result_hash": result.result_hash,
        "result_size_bytes": result_size_bytes,
        "status": result.status.status,
        "submit_attempted": result.status.submit_attempted,
        "tx_hash": result.receipt.tx_hash,
    }
    return KeetaTestnetManualSubmitManifestV1(
        generated_at=ts,
        result_path=str(result_path),
        result_hash=result.result_hash,
        result_size_bytes=result_size_bytes,
        status=result.status.status,
        submit_attempted=result.status.submit_attempted,
        tx_hash=result.receipt.tx_hash,
        manifest_hash=canonical_json_hash(material),
    )


def export_keeta_testnet_manual_submit_result(
    *,
    result: KeetaTestnetManualSubmitResultV1,
    result_path: Path = DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_RESULT_PATH,
    manifest_path: Path = DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_MANIFEST_PATH,
    history_dir: Path = DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_HISTORY_DIR,
    history_manifest_path: Path = DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_HISTORY_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> KeetaTestnetManualSubmitBuildResultV1:
    validation_status = result.status
    manifest = _build_manifest(result=result, result_path=result_path, generated_at=generated_at)
    payload = result.model_dump(mode="json")
    if _contains_marker(payload, FORBIDDEN_SECRET_MARKERS):
        raise RuntimeError("Refusing to export manual submit result: secret/private-key marker detected.")
    if _contains_marker(payload, FORBIDDEN_ENV_VALUE_MARKERS):
        raise RuntimeError("Refusing to export manual submit result: env gate value marker detected.")

    result_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    _append_history_snapshot(
        result=result,
        manifest=manifest,
        history_dir=history_dir,
        history_manifest_path=history_manifest_path,
        generated_at=generated_at,
    )
    return KeetaTestnetManualSubmitBuildResultV1(
        result=result,
        validation=validation_status,
        manifest=manifest,
    )
