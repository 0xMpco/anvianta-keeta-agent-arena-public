from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from agent_arena.contracts.keeta_set_info_anchor_v1 import KeetaSetInfoAnchorPayloadV1
from agent_arena.contracts.keeta_set_info_submit_approval_v1 import KeetaSetInfoSubmitApprovalArtifactV1
from agent_arena.contracts.keeta_set_info_submit_dry_run_v1 import KeetaSetInfoSubmitDryRunV1
from agent_arena.contracts.keeta_set_info_submit_planner_v1 import KeetaSetInfoSubmitPlanV1
from agent_arena.contracts.keeta_set_info_submit_readiness_gate_v1 import KeetaSetInfoSubmitReadinessGateV1
from agent_arena.contracts.keeta_testnet_submit_payload_wiring_v1 import KeetaTestnetSubmitPayloadWiringV1
from agent_arena.contracts.keeta_testnet_submit_sandbox_v1 import (
    KeetaTestnetSubmitSandboxBuildResultV1,
    KeetaTestnetSubmitSandboxManifestV1,
    KeetaTestnetSubmitSandboxReceiptV1,
    KeetaTestnetSubmitSandboxRequestV1,
    KeetaTestnetSubmitSandboxResultV1,
    KeetaTestnetSubmitSandboxSafetyGateV1,
    KeetaTestnetSubmitSandboxStatusV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.keeta.sdk_bridge import (
    INTROSPECTION_JSON_PATH,
    run_keeta_testnet_submit,
    validate_keeta_sdk_introspection_artifact,
)
from agent_arena.proof.keeta_set_info_anchor import validate_keeta_set_info_anchor_payload
from agent_arena.proof.keeta_set_info_submit_approval import validate_keeta_set_info_submit_approval_artifact
from agent_arena.proof.keeta_set_info_submit_dry_run import validate_keeta_set_info_submit_dry_run
from agent_arena.proof.keeta_set_info_submit_planner import validate_keeta_set_info_submit_plan
from agent_arena.proof.keeta_set_info_submit_readiness_gate import validate_keeta_set_info_submit_readiness_gate
from agent_arena.proof.keeta_testnet_submit_payload_wiring import (
    build_keeta_testnet_submit_payload_wiring,
    validate_keeta_testnet_submit_payload_wiring,
)


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEETA_TESTNET_SUBMIT_SANDBOX_RESULT_PATH = (
    ROOT / "artifacts" / "keeta_testnet_submit_sandbox" / "keeta_testnet_submit_sandbox_result.json"
)
DEFAULT_KEETA_TESTNET_SUBMIT_SANDBOX_MANIFEST_PATH = (
    ROOT / "artifacts" / "keeta_testnet_submit_sandbox" / "keeta_testnet_submit_sandbox_manifest.json"
)
EXPLICIT_CONFIRMATION = "I_UNDERSTAND_THIS_WRITES_TO_TESTNET"
ENV_SUBMIT_ENABLED = "ANVIANTA_KEETA_TESTNET_SUBMIT_ENABLED"
ENV_NETWORK = "ANVIANTA_KEETA_TESTNET_NETWORK"
ENV_CONFIRM = "ANVIANTA_KEETA_SET_INFO_CONFIRM"
SANDBOX_SDK_METHOD = "UserClient.setInfo(metadata)"


def _canonical_json_text(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _size_bytes(obj: Any) -> int:
    return len(_canonical_json_text(obj).encode("utf-8"))


def _contains_secret_marker(obj: Any) -> bool:
    sensitive_keys = {"anvianta_keeta_seed", "private_key", "secret_key", "mnemonic", "passphrase", "wallet_seed"}
    sensitive_value_markers = ("anvianta_keeta_seed=", "-----begin private key-----")

    def _walk(value: Any) -> bool:
        if isinstance(value, str):
            lowered = value.lower()
            return any(marker in lowered for marker in sensitive_value_markers)
        if isinstance(value, dict):
            for key, item in value.items():
                if str(key).lower() in sensitive_keys:
                    return True
                if _walk(item):
                    return True
            return False
        if isinstance(value, list):
            return any(_walk(v) for v in value)
        return False

    return _walk(obj)


def _clean_receipt_summary(value: Any) -> Any:
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            lowered = key.lower()
            if "seed" in lowered or "private" in lowered or "secret" in lowered or "passphrase" in lowered:
                out[key] = "[REDACTED]"
            else:
                out[key] = _clean_receipt_summary(item)
        return out
    if isinstance(value, list):
        return [_clean_receipt_summary(item) for item in value]
    return value


def _compute_sandbox_hash(result: KeetaTestnetSubmitSandboxResultV1) -> str:
    material = result.model_dump(mode="json")
    material["sandbox_hash"] = None
    return canonical_json_hash(material)


def _build_safety_gate(gate_id: str, passed: bool, message: str, details: dict[str, Any] | None = None) -> KeetaTestnetSubmitSandboxSafetyGateV1:
    return KeetaTestnetSubmitSandboxSafetyGateV1(
        gate_id=gate_id,
        passed=passed,
        message=message,
        details=details or {},
    )


def _env_gates() -> dict[str, bool]:
    return {
        ENV_SUBMIT_ENABLED: os.environ.get(ENV_SUBMIT_ENABLED) == "true",
        ENV_NETWORK: os.environ.get(ENV_NETWORK) == "testnet",
        ENV_CONFIRM: os.environ.get(ENV_CONFIRM) == EXPLICIT_CONFIRMATION,
    }


def discover_keeta_set_info_method() -> dict[str, Any]:
    artifact_path = Path(INTROSPECTION_JSON_PATH)
    if artifact_path.exists():
        try:
            payload = json.loads(artifact_path.read_text(encoding="utf-8"))
            validated = validate_keeta_sdk_introspection_artifact(payload)
            supports = bool(validated.get("supports_metadata_set_info"))
            method = validated.get("generic_anchor_method_selected")
            return {
                "source": "runtime_keeta_sdk_introspection_v1",
                "artifact_path": str(artifact_path),
                "supports_metadata_set_info": supports,
                "supports_generic_anchor_method": bool(validated.get("supports_generic_anchor_method")),
                "sdk_version": validated.get("sdk_version"),
                "method": method,
                "method_available": supports and isinstance(method, str) and "setinfo" in method.lower(),
            }
        except Exception as exc:  # pragma: no cover - defensive path
            return {
                "source": "runtime_keeta_sdk_introspection_v1",
                "artifact_path": str(artifact_path),
                "method_available": False,
                "error": f"introspection artifact parse failed: {exc}",
            }

    source_files = [
        ROOT / "keeta_bridge" / "src" / "introspect_sdk.ts",
        ROOT / "keeta_bridge" / "src" / "submit_anchor.ts",
    ]
    set_info_markers: dict[str, bool] = {}
    for source in source_files:
        if source.exists():
            text = source.read_text(encoding="utf-8")
            set_info_markers[str(source)] = "setInfo" in text
        else:
            set_info_markers[str(source)] = False
    likely_present = any(set_info_markers.values())
    return {
        "source": "bridge_source_scan_only",
        "artifact_path": str(artifact_path),
        "method_available": False,
        "method": SANDBOX_SDK_METHOD if likely_present else None,
        "supports_metadata_set_info": likely_present,
        "bridge_source_markers": set_info_markers,
        "warning": "Runtime SDK introspection artifact unavailable; method not runtime-resolved in sandbox.",
    }


def build_keeta_testnet_submit_sandbox_request(
    *,
    payload: KeetaSetInfoAnchorPayloadV1,
    submit_plan: KeetaSetInfoSubmitPlanV1,
    readiness_gate: KeetaSetInfoSubmitReadinessGateV1,
    dry_run: KeetaSetInfoSubmitDryRunV1,
    approval_artifact: KeetaSetInfoSubmitApprovalArtifactV1,
    mode: str = "DRY_RUN_ONLY",
    submit_attempt_requested: bool = False,
    explicit_human_approval_marker: str | None = None,
    payload_wiring: dict[str, Any] | None = None,
    requested_at: datetime | None = None,
) -> KeetaTestnetSubmitSandboxRequestV1:
    ts = (requested_at or approval_artifact.created_at).astimezone(UTC).replace(microsecond=0)
    return KeetaTestnetSubmitSandboxRequestV1(
        requested_at=ts,
        mode=mode,  # type: ignore[arg-type]
        submit_attempt_requested=submit_attempt_requested,
        explicit_human_approval_marker=explicit_human_approval_marker,
        source_payload_schema_version=payload.schema_version,
        source_submit_plan_schema_version=submit_plan.schema_version,
        source_readiness_gate_schema_version=readiness_gate.schema_version,
        source_dry_run_schema_version=dry_run.schema_version,
        source_approval_artifact_schema_version=approval_artifact.schema_version,
        payload_hash=submit_plan.source_payload_hash,
        metadata_hash=payload.metadata_hash,
        submit_plan_hash=submit_plan.submit_plan_hash,
        readiness_gate_hash=readiness_gate.readiness_gate_hash,
        dry_run_hash=dry_run.dry_run_hash,
        approval_artifact_hash=approval_artifact.approval_artifact_hash,
        readiness_gate_status=readiness_gate.status.status,
        dry_run_status=dry_run.status.status,
        approval_artifact_status=approval_artifact.status.status,
        payload=payload.model_dump(mode="json"),
        submit_plan=submit_plan.model_dump(mode="json"),
        readiness_gate=readiness_gate.model_dump(mode="json"),
        dry_run=dry_run.model_dump(mode="json"),
        approval_artifact=approval_artifact.model_dump(mode="json"),
        payload_wiring=payload_wiring or {},
    )


def validate_keeta_testnet_submit_sandbox_request(
    *,
    request: KeetaTestnetSubmitSandboxRequestV1,
) -> tuple[list[KeetaTestnetSubmitSandboxSafetyGateV1], list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    gates: list[KeetaTestnetSubmitSandboxSafetyGateV1] = []

    payload = KeetaSetInfoAnchorPayloadV1.model_validate(request.payload)
    submit_plan = KeetaSetInfoSubmitPlanV1.model_validate(request.submit_plan)
    readiness_gate = KeetaSetInfoSubmitReadinessGateV1.model_validate(request.readiness_gate)
    dry_run = KeetaSetInfoSubmitDryRunV1.model_validate(request.dry_run)
    approval = KeetaSetInfoSubmitApprovalArtifactV1.model_validate(request.approval_artifact)

    payload_validation = validate_keeta_set_info_anchor_payload(payload=payload)
    plan_validation = validate_keeta_set_info_submit_plan(submit_plan=submit_plan)
    readiness_validation = validate_keeta_set_info_submit_readiness_gate(readiness_gate=readiness_gate)
    dry_run_validation = validate_keeta_set_info_submit_dry_run(dry_run=dry_run)
    approval_validation = validate_keeta_set_info_submit_approval_artifact(artifact=approval)

    payload_ok = payload_validation.valid and request.payload_hash == submit_plan.source_payload_hash
    gates.append(
        _build_safety_gate(
            "payload_valid",
            payload_ok,
            "Payload and source hash are valid." if payload_ok else "Payload invalid or source hash mismatch.",
            {"payload_hash": request.payload_hash},
        )
    )
    if not payload_ok:
        errors.extend(payload_validation.errors or ["payload validation failed"])

    plan_ok = plan_validation.valid and request.submit_plan_hash == submit_plan.submit_plan_hash
    gates.append(
        _build_safety_gate(
            "submit_plan_valid",
            plan_ok,
            "Submit plan is valid." if plan_ok else "Submit plan validation failed.",
            {"submit_plan_hash": request.submit_plan_hash},
        )
    )
    if not plan_ok:
        errors.extend(plan_validation.errors or ["submit plan validation failed"])

    readiness_ok = readiness_validation.status not in {"BLOCKED", "INVALID_CONFIGURATION"}
    gates.append(
        _build_safety_gate(
            "readiness_gate_allows_review",
            readiness_ok,
            "Readiness gate is not blocked." if readiness_ok else "Readiness gate is blocked.",
            {"readiness_status": readiness_validation.status},
        )
    )
    if not readiness_ok:
        errors.extend(readiness_validation.errors or ["readiness gate blocked"])

    dry_run_ok = dry_run_validation.status == "DRY_RUN_READY"
    gates.append(
        _build_safety_gate(
            "dry_run_ready",
            dry_run_ok,
            "Dry-run status is DRY_RUN_READY." if dry_run_ok else "Dry-run status is not DRY_RUN_READY.",
            {"dry_run_status": dry_run_validation.status},
        )
    )
    if not dry_run_ok:
        errors.extend(dry_run_validation.errors or ["dry-run status is not DRY_RUN_READY"])

    approval_ok = len(approval_validation.errors) == 0
    gates.append(
        _build_safety_gate(
            "approval_artifact_present_and_valid",
            approval_ok,
            "Approval artifact is present and structurally valid."
            if approval_ok
            else "Approval artifact invalid for guarded sandbox submit review.",
            {"approval_status": approval_validation.status},
        )
    )
    if not approval_ok:
        errors.extend(approval_validation.errors or ["approval artifact invalid"])

    explicit_marker_present = bool(
        (request.explicit_human_approval_marker or "") == EXPLICIT_CONFIRMATION
        or os.environ.get(ENV_CONFIRM) == EXPLICIT_CONFIRMATION
    )
    gates.append(
        _build_safety_gate(
            "explicit_human_marker_present",
            explicit_marker_present,
            "Explicit human marker present."
            if explicit_marker_present
            else "Explicit human marker missing (request marker or env confirmation).",
        )
    )

    if _contains_secret_marker(request.model_dump(mode="json")):
        errors.append("sandbox request contains forbidden secret-like marker")

    warnings.extend(dry_run_validation.warnings)
    warnings.extend(approval_validation.warnings)
    return gates, list(dict.fromkeys(errors)), list(dict.fromkeys(warnings))


def evaluate_keeta_testnet_submit_safety_gates(
    *,
    request: KeetaTestnetSubmitSandboxRequestV1,
) -> tuple[
    dict[str, Any],
    list[KeetaTestnetSubmitSandboxSafetyGateV1],
    list[str],
    list[str],
]:
    gates, errors, warnings = validate_keeta_testnet_submit_sandbox_request(request=request)
    sdk_method_discovery = discover_keeta_set_info_method()
    sdk_available = bool(sdk_method_discovery.get("method_available"))
    gates.append(
        _build_safety_gate(
            "sdk_set_info_method_resolved",
            sdk_available,
            "SDK setInfo method resolved." if sdk_available else "SDK setInfo method unresolved in sandbox.",
            {"source": sdk_method_discovery.get("source")},
        )
    )

    env_gate_summary = _env_gates()
    gates.append(
        _build_safety_gate(
            "env_gates_all_present",
            all(env_gate_summary.values()),
            "All env submit gates are present." if all(env_gate_summary.values()) else "One or more env submit gates are missing.",
            env_gate_summary,
        )
    )
    return sdk_method_discovery, gates, errors, warnings


def _status_from_conditions(
    *,
    request: KeetaTestnetSubmitSandboxRequestV1,
    sdk_method_available: bool,
    env_gates_ok: bool,
    has_other_errors: bool,
    approval_status_ok: bool,
    payload_status_ok: bool,
) -> str:
    if not payload_status_ok:
        return "INVALID_PAYLOAD"
    if not approval_status_ok:
        return "INVALID_APPROVAL_ARTIFACT"
    if request.mode == "DRY_RUN_ONLY":
        return "DRY_RUN_ONLY"
    if has_other_errors:
        return "BLOCKED_BY_ENV_GATES"
    if not env_gates_ok:
        return "BLOCKED_BY_ENV_GATES"
    if not sdk_method_available:
        return "SDK_METHOD_UNAVAILABLE"
    return "READY_FOR_EXPLICIT_TESTNET_SUBMIT"


def build_keeta_testnet_submit_sandbox_result(
    *,
    request: KeetaTestnetSubmitSandboxRequestV1,
    generated_at: datetime | None = None,
    submitter: Callable[[], dict[str, Any]] | None = None,
) -> KeetaTestnetSubmitSandboxResultV1:
    ts = (generated_at or request.requested_at).astimezone(UTC).replace(microsecond=0)
    sdk_discovery, gates, errors, warnings = evaluate_keeta_testnet_submit_safety_gates(request=request)
    env_summary = _env_gates()
    env_gates_ok = all(env_summary.values())
    sdk_available = bool(sdk_discovery.get("method_available"))
    payload_contract = KeetaSetInfoAnchorPayloadV1.model_validate(request.payload)
    payload_validation = validate_keeta_set_info_anchor_payload(payload=payload_contract)
    approval_validation = validate_keeta_set_info_submit_approval_artifact(
        artifact=KeetaSetInfoSubmitApprovalArtifactV1.model_validate(request.approval_artifact)
    )

    payload_wiring_preview: dict[str, Any] = {}
    payload_wiring_ready = False
    try:
        if request.payload_wiring:
            wiring = KeetaTestnetSubmitPayloadWiringV1.model_validate(request.payload_wiring)
        else:
            wiring = build_keeta_testnet_submit_payload_wiring(payload=payload_contract, generated_at=ts)
        wiring_validation = validate_keeta_testnet_submit_payload_wiring(wiring=wiring)
        payload_wiring_ready = wiring_validation.valid and wiring_validation.status == "WIRED_DRY_RUN_READY"
        payload_wiring_preview = wiring.submit_argument_preview
        gates.append(
            _build_safety_gate(
                "payload_wiring_ready",
                payload_wiring_ready,
                "Payload wiring is ready with conservative fixture candidate."
                if payload_wiring_ready
                else "Payload wiring is not ready for explicit submit path.",
                {
                    "wiring_status": wiring_validation.status,
                    "selected_candidate_type": wiring.selected_candidate_type,
                    "selected_candidate_id": wiring.selected_candidate_id,
                },
            )
        )
        if not payload_wiring_ready:
            message = "payload wiring is not ready for explicit submit path"
            if request.mode == "EXPLICIT_TESTNET_SUBMIT_ENABLED":
                errors.append(message)
            else:
                warnings.append(message)
    except Exception as exc:
        gates.append(
            _build_safety_gate(
                "payload_wiring_ready",
                False,
                "Payload wiring build/validation failed.",
                {"error": f"{type(exc).__name__}: {exc}"},
            )
        )
        payload_wiring_preview = {
            "method": "UserClient.setInfo",
            "info_arg": {},
            "options_arg": None,
            "error": f"{type(exc).__name__}: {exc}",
        }
        if request.mode == "EXPLICIT_TESTNET_SUBMIT_ENABLED":
            errors.append("payload wiring build/validation failed")
        else:
            warnings.append("payload wiring build/validation failed")

    gate_by_id = {gate.gate_id: gate for gate in gates}
    payload_status_ok = gate_by_id.get("payload_valid").passed if gate_by_id.get("payload_valid") else payload_validation.valid
    approval_status_ok = (
        gate_by_id.get("approval_artifact_present_and_valid").passed
        if gate_by_id.get("approval_artifact_present_and_valid")
        else len(approval_validation.errors) == 0
    )
    non_payload_non_approval_errors = bool(
        errors and not (not payload_status_ok or not approval_status_ok)
    )

    status_value = _status_from_conditions(
        request=request,
        sdk_method_available=sdk_available,
        env_gates_ok=env_gates_ok,
        has_other_errors=non_payload_non_approval_errors,
        approval_status_ok=approval_status_ok,
        payload_status_ok=payload_status_ok,
    )

    submit_attempted = False
    submit_succeeded = False
    submit_failed = False
    attempted_at: datetime | None = None
    tx_hash: str | None = None
    raw_receipt_summary: dict[str, Any] | None = None
    error_summary: str | None = None

    should_attempt_submit = (
        request.mode == "EXPLICIT_TESTNET_SUBMIT_ENABLED"
        and request.submit_attempt_requested
        and status_value == "READY_FOR_EXPLICIT_TESTNET_SUBMIT"
    )
    if should_attempt_submit:
        submit_attempted = True
        attempted_at = ts
        status_value = "SUBMIT_ATTEMPTED"
        submit_fn = submitter or run_keeta_testnet_submit
        try:
            submit_out = submit_fn()
            raw_receipt_summary = _clean_receipt_summary(
                {
                    "status": submit_out.get("submit_status"),
                    "tx_hash": submit_out.get("tx_hash"),
                    "mode": submit_out.get("mode"),
                    "anchor_payload_hash": submit_out.get("anchor_payload_hash"),
                }
            )
            tx_hash = submit_out.get("tx_hash")
            submit_succeeded = True
            status_value = "SUBMIT_SUCCEEDED"
        except Exception as exc:
            submit_failed = True
            status_value = "SUBMIT_FAILED"
            error_summary = f"{type(exc).__name__}: {exc}"
            warnings.append("Submit attempt failed in guarded sandbox.")

    receipt = KeetaTestnetSubmitSandboxReceiptV1(
        attempted_at=attempted_at,
        target_network="testnet",
        sdk_method=SANDBOX_SDK_METHOD,
        payload_hash=request.payload_hash,
        metadata_hash=request.metadata_hash,
        tx_hash=tx_hash,
        raw_receipt_summary=raw_receipt_summary,
        error_summary=error_summary,
    )

    status = KeetaTestnetSubmitSandboxStatusV1(
        status=status_value,  # type: ignore[arg-type]
        valid=status_value in {"DRY_RUN_ONLY", "READY_FOR_EXPLICIT_TESTNET_SUBMIT", "SUBMIT_SUCCEEDED"},
        dry_run_only=(status_value == "DRY_RUN_ONLY"),
        blocked_by_env_gates=(status_value == "BLOCKED_BY_ENV_GATES"),
        ready_for_explicit_testnet_submit=(status_value == "READY_FOR_EXPLICIT_TESTNET_SUBMIT"),
        submit_attempted=submit_attempted or status_value in {"SUBMIT_ATTEMPTED", "SUBMIT_SUCCEEDED", "SUBMIT_FAILED"},
        submit_succeeded=submit_succeeded or status_value == "SUBMIT_SUCCEEDED",
        submit_failed=submit_failed or status_value in {"SUBMIT_FAILED"},
        errors=list(dict.fromkeys(errors + ([error_summary] if error_summary else []))),
        warnings=list(dict.fromkeys(warnings)),
    )

    result = KeetaTestnetSubmitSandboxResultV1(
        generated_at=ts,
        mode=request.mode,
        status=status,
        env_gate_summary=env_summary,
        sdk_method_discovery=sdk_discovery,
        payload_wiring_preview=payload_wiring_preview,
        safety_gates=gates,
        receipt=receipt,
        sandbox_hash="sha256:pending",
    )
    result.sandbox_hash = _compute_sandbox_hash(result)
    return result


def build_keeta_testnet_submit_sandbox_manifest(
    *,
    result: KeetaTestnetSubmitSandboxResultV1,
    result_path: Path = DEFAULT_KEETA_TESTNET_SUBMIT_SANDBOX_RESULT_PATH,
    generated_at: datetime | None = None,
) -> KeetaTestnetSubmitSandboxManifestV1:
    ts = (generated_at or result.generated_at).astimezone(UTC).replace(microsecond=0)
    result_size_bytes = _size_bytes(result.model_dump(mode="json"))
    manifest_material = {
        "schema_version": "agent_arena.keeta_testnet_submit_sandbox_manifest.v1",
        "result_path": str(result_path),
        "result_hash": result.sandbox_hash,
        "result_size_bytes": result_size_bytes,
        "status": result.status.status,
        "mode": result.mode,
        "submit_attempted": result.status.submit_attempted,
        "tx_hash": result.receipt.tx_hash,
    }
    return KeetaTestnetSubmitSandboxManifestV1(
        generated_at=ts,
        result_path=str(result_path),
        result_hash=result.sandbox_hash,
        result_size_bytes=result_size_bytes,
        status=result.status.status,
        mode=result.mode,
        submit_attempted=result.status.submit_attempted,
        tx_hash=result.receipt.tx_hash,
        manifest_hash=canonical_json_hash(manifest_material),
    )


def export_keeta_testnet_submit_sandbox_result(
    *,
    request: KeetaTestnetSubmitSandboxRequestV1,
    result: KeetaTestnetSubmitSandboxResultV1,
    result_path: Path = DEFAULT_KEETA_TESTNET_SUBMIT_SANDBOX_RESULT_PATH,
    manifest_path: Path = DEFAULT_KEETA_TESTNET_SUBMIT_SANDBOX_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> KeetaTestnetSubmitSandboxBuildResultV1:
    if _contains_secret_marker(result.model_dump(mode="json")):
        raise RuntimeError("Refusing to export sandbox artifact: secret-like marker detected.")
    if any(not value for value in result.env_gate_summary.values()):
        # Never export environment values; booleans only.
        pass

    validation = result.status
    manifest = build_keeta_testnet_submit_sandbox_manifest(
        result=result,
        result_path=result_path,
        generated_at=generated_at,
    )

    result_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    result_path.write_text(
        json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return KeetaTestnetSubmitSandboxBuildResultV1(
        request=request,
        result=result,
        validation=validation,
        manifest=manifest,
    )
