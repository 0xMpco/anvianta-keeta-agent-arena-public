from __future__ import annotations

import json
import os
import re
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from agent_arena.contracts.keeta_testnet_manual_recover_executor_v1 import (
    KeetaTestnetManualRecoverBuildResultV1,
    KeetaTestnetManualRecoverManifestV1,
    KeetaTestnetManualRecoverReceiptV1,
    KeetaTestnetManualRecoverRequestV1,
    KeetaTestnetManualRecoverResultV1,
    KeetaTestnetManualRecoverSafetyGateV1,
    KeetaTestnetManualRecoverStatusV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.keeta.sdk_bridge import DEFAULT_KEETA_BRIDGE_TIMEOUT_SECONDS, run_keeta_testnet_recover


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_RESULT_PATH = (
    ROOT
    / "artifacts"
    / "keeta_testnet_manual_submit_executor"
    / "keeta_testnet_manual_submit_result.json"
)
DEFAULT_KEETA_TESTNET_MANUAL_RECOVER_RESULT_PATH = (
    ROOT
    / "artifacts"
    / "keeta_testnet_manual_recover_executor"
    / "keeta_testnet_manual_recover_result.json"
)
DEFAULT_KEETA_TESTNET_MANUAL_RECOVER_MANIFEST_PATH = (
    ROOT
    / "artifacts"
    / "keeta_testnet_manual_recover_executor"
    / "keeta_testnet_manual_recover_manifest.json"
)

ENV_RECOVER_ENABLED = "ANVIANTA_KEETA_TESTNET_RECOVER_ENABLED"
ENV_RECOVER_NETWORK = "ANVIANTA_KEETA_TESTNET_NETWORK"
ENV_RECOVER_CONFIRM = "ANVIANTA_KEETA_RECOVER_CONFIRM"
RECOVER_CONFIRMATION_TEXT = "I_UNDERSTAND_THIS_ATTEMPTS_TESTNET_RECOVER"

LEGACY_SUBMIT_ENABLE_ENV = "ANVIANTA_KEETA_ENABLE_SUBMIT"
LEGACY_SUBMIT_NETWORK_ENV = "ANVIANTA_KEETA_NETWORK"

SIGNER_SEED_HEX_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")
EXPECTED_SIGNER_SEED_FORMAT_DESCRIPTION = (
    "32-byte hex string (exactly 64 hex characters, no 0x prefix, case-insensitive)."
)

RECOVER_FAILURE_CLASS = "NETWORK_CONSENSUS_VOTE_CONFLICT"
MANUAL_SUBMIT_RESULT_SCHEMA_VERSION = "agent_arena.keeta_testnet_manual_submit_result.v1"
ERROR_SUMMARY_MAX_LENGTH = 500
MANUAL_RECOVER_BRIDGE_TIMEOUT_SECONDS_DEFAULT = float(DEFAULT_KEETA_BRIDGE_TIMEOUT_SECONDS)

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
    "anvianta_keeta_testnet_recover_enabled=true",
    "anvianta_keeta_testnet_network=testnet",
    "i_understand_this_attempts_testnet_recover",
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


def _bounded_error_summary(exc: Exception) -> str:
    summary = f"{type(exc).__name__}: {str(exc)}"
    summary = re.sub(
        r"previous votes\s*=\s*\[.*",
        "vote history details redacted",
        summary,
        flags=re.IGNORECASE | re.DOTALL,
    )
    summary = re.sub(r"anvianta_keeta_seed\s*=\s*[^\s\"]+", "SEED=[redacted]", summary, flags=re.IGNORECASE)
    if len(summary) > ERROR_SUMMARY_MAX_LENGTH:
        summary = summary[: ERROR_SUMMARY_MAX_LENGTH - 15].rstrip() + "... [truncated]"
    return summary


def _bounded_interrupt_summary(exc: BaseException) -> str:
    summary = f"{type(exc).__name__}: manual recover attempt interrupted by operator/signal"
    if len(summary) > ERROR_SUMMARY_MAX_LENGTH:
        summary = summary[: ERROR_SUMMARY_MAX_LENGTH - 15].rstrip() + "... [truncated]"
    return summary


def _is_sha256(value: str) -> bool:
    return isinstance(value, str) and value.startswith("sha256:") and len(value) >= 16


def _safety_gate(
    gate_id: str,
    passed: bool,
    ok_message: str,
    fail_message: str,
    details: dict[str, Any] | None = None,
) -> KeetaTestnetManualRecoverSafetyGateV1:
    return KeetaTestnetManualRecoverSafetyGateV1(
        gate_id=gate_id,
        passed=passed,
        message=(ok_message if passed else fail_message),
        details=details or {},
    )


def _env_gate_summary() -> dict[str, bool]:
    return {
        ENV_RECOVER_ENABLED: os.environ.get(ENV_RECOVER_ENABLED) == "true",
        ENV_RECOVER_NETWORK: os.environ.get(ENV_RECOVER_NETWORK) == "testnet",
        ENV_RECOVER_CONFIRM: os.environ.get(ENV_RECOVER_CONFIRM) == RECOVER_CONFIRMATION_TEXT,
    }


def _signer_presence() -> dict[str, bool]:
    seed = os.environ.get("ANVIANTA_KEETA_SEED")
    seed_present = bool(seed)
    seed_format_valid = bool(seed and SIGNER_SEED_HEX_PATTERN.fullmatch(seed))
    return {
        "seed_env_present": seed_present,
        "seed_format_valid": seed_format_valid,
    }


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Missing required manual submit result artifact for recover executor: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _is_manual_submit_result_artifact(submit_result: dict[str, Any]) -> bool:
    schema_version = str(submit_result.get("schema_version", ""))
    status = submit_result.get("status")
    receipt = submit_result.get("receipt")
    return (
        schema_version == MANUAL_SUBMIT_RESULT_SCHEMA_VERSION
        and isinstance(status, dict)
        and isinstance(receipt, dict)
        and isinstance(status.get("status"), str)
        and "submit_attempted" in status
    )


def _classify_submit_failure(submit_result: dict[str, Any]) -> tuple[str | None, bool]:
    if not _is_manual_submit_result_artifact(submit_result):
        return None, False

    status_value = str(submit_result.get("status", {}).get("status", ""))
    receipt = submit_result.get("receipt", {})
    tx_hash = receipt.get("tx_hash")
    error_summary = str(receipt.get("error_summary") or "")
    lowered = error_summary.lower()

    if RECOVER_FAILURE_CLASS in error_summary:
        return RECOVER_FAILURE_CLASS, True

    equivalent_markers = (
        "existing vote for a successor",
        "ledger_successor_vote_exists",
        "vote-staple",
        "did not complete publishing",
        "cannot vote for this block",
    )
    equivalent = any(marker in lowered for marker in equivalent_markers)
    if equivalent and status_value == "SUBMIT_FAILED" and tx_hash in (None, ""):
        return "EQUIVALENT_INCOMPLETE_VOTE_STAPLE_STATE", True

    return None, False


def _to_relative_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _compute_result_hash(result: KeetaTestnetManualRecoverResultV1) -> str:
    material = result.model_dump(mode="json")
    material["result_hash"] = None
    return canonical_json_hash(material)


@contextmanager
def _bridge_recover_env() -> Any:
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


def build_keeta_testnet_manual_recover_request(
    *,
    submit_result: dict[str, Any],
    source_manual_submit_result_path: Path,
    attempt_recover: bool = False,
    requested_at: datetime | None = None,
) -> KeetaTestnetManualRecoverRequestV1:
    ts = (requested_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    source_schema_version = str(submit_result.get("schema_version") or "unknown_schema")
    failure_class, equivalent_state = _classify_submit_failure(submit_result)
    if _is_manual_submit_result_artifact(submit_result):
        status_value = str(submit_result.get("status", {}).get("status", "UNKNOWN"))
        tx_hash = submit_result.get("receipt", {}).get("tx_hash")
    else:
        status_value = "SOURCE_ARTIFACT_NOT_MANUAL_SUBMIT_RESULT"
        tx_hash = None

    return KeetaTestnetManualRecoverRequestV1(
        requested_at=ts,
        attempt_recover=attempt_recover,
        source_manual_submit_result_path=_to_relative_path(source_manual_submit_result_path),
        source_manual_submit_result_schema_version=source_schema_version,
        source_manual_submit_result_hash=canonical_json_hash(submit_result),
        source_manual_submit_status=status_value,
        source_manual_submit_failure_class=failure_class,
        source_manual_submit_tx_hash=(str(tx_hash) if tx_hash else None),
        equivalent_incomplete_vote_staple_state=equivalent_state,
        expected_sdk_method="UserClient.recover",
        env_gate_summary=_env_gate_summary(),
        signer_config_presence=_signer_presence(),
        signer_seed_format_expected=EXPECTED_SIGNER_SEED_FORMAT_DESCRIPTION,
    )


def validate_keeta_testnet_manual_recover_request(
    *,
    request: KeetaTestnetManualRecoverRequestV1,
) -> tuple[list[KeetaTestnetManualRecoverSafetyGateV1], list[str], list[str]]:
    gates: list[KeetaTestnetManualRecoverSafetyGateV1] = []
    errors: list[str] = []
    warnings: list[str] = []

    env_gate_names = {ENV_RECOVER_ENABLED, ENV_RECOVER_NETWORK, ENV_RECOVER_CONFIRM}
    env_gate_known = set(request.env_gate_summary.keys()) == env_gate_names
    gates.append(
        _safety_gate(
            "env_gate_names_known",
            env_gate_known,
            "Required recover env gate names are present.",
            "Required recover env gate names mismatch.",
        )
    )
    if not env_gate_known:
        errors.append("Recover env gate names mismatch.")

    env_gates_all_true = all(request.env_gate_summary.values()) if env_gate_known else False
    gates.append(
        _safety_gate(
            "env_gates_all_true",
            env_gates_all_true,
            "All recover env gates are true.",
            "One or more recover env gates are false.",
            details=request.env_gate_summary,
        )
    )

    sdk_method_ok = request.expected_sdk_method == "UserClient.recover"
    gates.append(
        _safety_gate(
            "sdk_method_is_userclient_recover",
            sdk_method_ok,
            "Expected SDK method is UserClient.recover.",
            "Expected SDK method mismatch.",
            details={"expected_sdk_method": request.expected_sdk_method},
        )
    )

    signer_present = bool(request.signer_config_presence.get("seed_env_present", False))
    gates.append(
        _safety_gate(
            "source_artifact_schema_is_manual_submit_result",
            request.source_manual_submit_result_schema_version == MANUAL_SUBMIT_RESULT_SCHEMA_VERSION,
            "Source artifact schema is a manual submit result.",
            "Source artifact schema is not a manual submit result.",
            details={
                "source_manual_submit_result_schema_version": request.source_manual_submit_result_schema_version,
                "expected_source_schema_version": MANUAL_SUBMIT_RESULT_SCHEMA_VERSION,
            },
        )
    )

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

    recoverable_state = (
        request.source_manual_submit_failure_class == RECOVER_FAILURE_CLASS
        or request.equivalent_incomplete_vote_staple_state
    )
    gates.append(
        _safety_gate(
            "recoverable_submit_state",
            recoverable_state,
            "Manual submit state indicates recoverable vote-staple conflict/incomplete state.",
            "Manual submit state does not indicate recoverable vote-staple conflict/incomplete state.",
            details={
                "source_manual_submit_status": request.source_manual_submit_status,
                "source_manual_submit_failure_class": request.source_manual_submit_failure_class,
                "source_manual_submit_tx_hash": request.source_manual_submit_tx_hash,
                "equivalent_incomplete_vote_staple_state": request.equivalent_incomplete_vote_staple_state,
            },
        )
    )

    if not _is_sha256(request.source_manual_submit_result_hash):
        errors.append("Invalid source manual submit result hash.")
    if request.source_manual_submit_result_schema_version != MANUAL_SUBMIT_RESULT_SCHEMA_VERSION:
        errors.append("Source artifact is not a manual submit result artifact.")

    if _contains_marker(request.model_dump(mode="json"), FORBIDDEN_SECRET_MARKERS):
        errors.append("Request contains forbidden secret/private-key markers.")
    if _contains_marker(request.model_dump(mode="json"), FORBIDDEN_ENV_VALUE_MARKERS):
        errors.append("Request contains forbidden env gate values.")

    if not request.attempt_recover:
        warnings.append("Attempt flag not provided; executor remains in dry-run mode.")

    return gates, errors, warnings


def evaluate_keeta_testnet_manual_recover_gates(
    *,
    request: KeetaTestnetManualRecoverRequestV1,
) -> tuple[str, list[KeetaTestnetManualRecoverSafetyGateV1], list[str], list[str], bool]:
    gates, errors, warnings = validate_keeta_testnet_manual_recover_request(request=request)
    gate_map = {gate.gate_id: gate.passed for gate in gates}

    if not request.attempt_recover:
        return "DRY_RUN_ONLY", gates, errors, warnings, False

    if not gate_map.get("env_gates_all_true", False):
        return "BLOCKED_BY_ENV_GATES", gates, errors, warnings, False
    if not gate_map.get("signer_config_present", False):
        return "BLOCKED_MISSING_SIGNER_CONFIG", gates, errors, warnings, False
    if not gate_map.get("signer_seed_format_valid", False):
        return "BLOCKED_INVALID_SIGNER_FORMAT", gates, errors, warnings, False
    if not gate_map.get("source_artifact_schema_is_manual_submit_result", False):
        return "BLOCKED_NOT_RECOVERABLE_SUBMIT_STATE", gates, errors, warnings, False
    if not gate_map.get("recoverable_submit_state", False):
        return "BLOCKED_NOT_RECOVERABLE_SUBMIT_STATE", gates, errors, warnings, False
    if not gate_map.get("sdk_method_is_userclient_recover", False):
        return "SDK_METHOD_UNAVAILABLE", gates, errors, warnings, False
    if errors:
        return "BLOCKED_NOT_RECOVERABLE_SUBMIT_STATE", gates, errors, warnings, False

    return "RECOVER_ATTEMPTED", gates, errors, warnings, True


def run_keeta_testnet_manual_recover_executor(
    *,
    attempt_recover: bool = False,
    source_manual_submit_result_path: Path = DEFAULT_KEETA_TESTNET_MANUAL_SUBMIT_RESULT_PATH,
    submit_result_override: dict[str, Any] | None = None,
    requested_at: datetime | None = None,
    generated_at: datetime | None = None,
    recoverer: Callable[[], dict[str, Any]] | None = None,
    bridge_timeout_seconds: float = MANUAL_RECOVER_BRIDGE_TIMEOUT_SECONDS_DEFAULT,
) -> KeetaTestnetManualRecoverResultV1:
    submit_result = submit_result_override if submit_result_override is not None else _read_json(source_manual_submit_result_path)

    request = build_keeta_testnet_manual_recover_request(
        submit_result=submit_result,
        source_manual_submit_result_path=source_manual_submit_result_path,
        attempt_recover=attempt_recover,
        requested_at=requested_at,
    )
    status_value, gates, errors, warnings, should_attempt = evaluate_keeta_testnet_manual_recover_gates(request=request)

    ts = (generated_at or request.requested_at).astimezone(UTC).replace(microsecond=0)
    receipt = KeetaTestnetManualRecoverReceiptV1(
        attempted_at=(ts if should_attempt else None),
        recover_attempted=bool(should_attempt),
        recover_succeeded=False,
    )

    recover_succeeded = False
    recover_failed = False

    if should_attempt:
        try:
            with _bridge_recover_env():
                if recoverer is not None:
                    raw = recoverer()
                else:
                    raw = run_keeta_testnet_recover(timeout_seconds=bridge_timeout_seconds)
            sanitized = _clean_summary(raw)
            receipt.tx_hash = sanitized.get("tx_hash") if isinstance(sanitized, dict) else None
            if isinstance(sanitized, dict):
                receipt.receipt_status = (
                    str(sanitized.get("recover_status")) if sanitized.get("recover_status") is not None else None
                )
            receipt.recover_succeeded = True
            recover_succeeded = True
            status_value = "RECOVER_SUCCEEDED"
        except TimeoutError as exc:
            recover_failed = True
            status_value = "RECOVER_TIMEOUT"
            receipt.error_summary = _bounded_error_summary(exc)
            warnings.append("Manual recover attempt timed out.")
        except KeyboardInterrupt as exc:
            recover_failed = True
            status_value = "RECOVER_INTERRUPTED"
            receipt.error_summary = _bounded_interrupt_summary(exc)
            warnings.append("Manual recover attempt interrupted.")
        except Exception as exc:
            recover_failed = True
            status_value = "RECOVER_FAILED"
            receipt.error_summary = _bounded_error_summary(exc)
            warnings.append("Manual recover attempt failed.")

    blocked = status_value.startswith("BLOCKED") or status_value == "SDK_METHOD_UNAVAILABLE"
    status = KeetaTestnetManualRecoverStatusV1(
        status=status_value,  # type: ignore[arg-type]
        valid=(status_value in {"DRY_RUN_ONLY", "RECOVER_SUCCEEDED"}),
        dry_run_only=(status_value == "DRY_RUN_ONLY"),
        blocked=blocked,
        recover_attempted=bool(should_attempt),
        recover_succeeded=recover_succeeded,
        recover_failed=recover_failed,
        errors=list(dict.fromkeys(errors + ([receipt.error_summary] if receipt.error_summary else []))),
        warnings=list(dict.fromkeys(warnings)),
    )

    result = KeetaTestnetManualRecoverResultV1(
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
    result: KeetaTestnetManualRecoverResultV1,
    result_path: Path = DEFAULT_KEETA_TESTNET_MANUAL_RECOVER_RESULT_PATH,
    generated_at: datetime | None = None,
) -> KeetaTestnetManualRecoverManifestV1:
    ts = (generated_at or result.generated_at).astimezone(UTC).replace(microsecond=0)
    result_size_bytes = _size_bytes(result.model_dump(mode="json"))
    material = {
        "schema_version": "agent_arena.keeta_testnet_manual_recover_manifest.v1",
        "result_path": str(result_path),
        "result_hash": result.result_hash,
        "result_size_bytes": result_size_bytes,
        "status": result.status.status,
        "recover_attempted": result.status.recover_attempted,
        "recover_succeeded": result.status.recover_succeeded,
        "tx_hash": result.receipt.tx_hash,
    }
    return KeetaTestnetManualRecoverManifestV1(
        generated_at=ts,
        result_path=str(result_path),
        result_hash=result.result_hash,
        result_size_bytes=result_size_bytes,
        status=result.status.status,
        recover_attempted=result.status.recover_attempted,
        recover_succeeded=result.status.recover_succeeded,
        tx_hash=result.receipt.tx_hash,
        manifest_hash=canonical_json_hash(material),
    )


def export_keeta_testnet_manual_recover_result(
    *,
    result: KeetaTestnetManualRecoverResultV1,
    result_path: Path = DEFAULT_KEETA_TESTNET_MANUAL_RECOVER_RESULT_PATH,
    manifest_path: Path = DEFAULT_KEETA_TESTNET_MANUAL_RECOVER_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> KeetaTestnetManualRecoverBuildResultV1:
    validation_status = result.status
    manifest = _build_manifest(result=result, result_path=result_path, generated_at=generated_at)
    payload = result.model_dump(mode="json")

    if _contains_marker(payload, FORBIDDEN_SECRET_MARKERS):
        raise RuntimeError("Refusing to export manual recover result: secret/private-key marker detected.")
    if _contains_marker(payload, FORBIDDEN_ENV_VALUE_MARKERS):
        raise RuntimeError("Refusing to export manual recover result: env gate value marker detected.")

    result_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return KeetaTestnetManualRecoverBuildResultV1(
        result=result,
        validation=validation_status,
        manifest=manifest,
    )
