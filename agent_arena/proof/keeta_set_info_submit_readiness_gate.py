from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.keeta_set_info_anchor_v1 import KeetaSetInfoAnchorPayloadV1
from agent_arena.contracts.keeta_set_info_submit_planner_v1 import KeetaSetInfoSubmitPlanV1
from agent_arena.contracts.keeta_set_info_submit_readiness_gate_v1 import (
    KeetaSetInfoSubmitReadinessBuildResultV1,
    KeetaSetInfoSubmitReadinessCheckV1,
    KeetaSetInfoSubmitReadinessGateV1,
    KeetaSetInfoSubmitReadinessManifestV1,
    KeetaSetInfoSubmitReadinessStatusV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.keeta_set_info_anchor import (
    DEFAULT_MAX_KEETA_SET_INFO_PAYLOAD_SIZE_BYTES,
    validate_keeta_set_info_anchor_payload,
)
from agent_arena.proof.keeta_set_info_submit_planner import validate_keeta_set_info_submit_plan


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_GATE_PATH = (
    ROOT / "artifacts" / "keeta_set_info_submit_readiness_gate" / "keeta_set_info_submit_readiness_gate.json"
)
DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_MANIFEST_PATH = (
    ROOT
    / "artifacts"
    / "keeta_set_info_submit_readiness_gate"
    / "keeta_set_info_submit_readiness_gate_manifest.json"
)
DEFAULT_TARGET_NETWORK = "KEETA_TESTNET_PLACEHOLDER"
REQUIRED_CHECK_IDS = [
    "payload_valid",
    "planner_valid",
    "payload_size_within_limit",
    "metadata_hash_exists",
    "planner_safety_flags_all_true",
    "no_submit_endpoint_enabled",
    "target_network_placeholder_valid",
    "no_private_keys_configured",
    "no_network_mode_enabled",
    "schema_versions_present",
    "required_hashes_present",
    "future_mapping_placeholders_resolved",
]
CONFIG_CHECK_IDS = {
    "no_submit_endpoint_enabled",
    "no_private_keys_configured",
    "no_network_mode_enabled",
    "schema_versions_present",
}


def _canonical_json_text(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _size_bytes(obj: Any) -> int:
    return len(_canonical_json_text(obj).encode("utf-8"))


def _contains_secret_marker(obj: Any) -> bool:
    markers = ("private_key", "anvianta_keeta_seed", "mnemonic", "secret_key")

    def _walk(value: Any) -> bool:
        if isinstance(value, str):
            lower = value.lower()
            return any(marker in lower for marker in markers)
        if isinstance(value, dict):
            return any(_walk(v) for v in value.values())
        if isinstance(value, list):
            return any(_walk(v) for v in value)
        return False

    return _walk(obj)


def _compute_readiness_gate_hash(gate: KeetaSetInfoSubmitReadinessGateV1) -> str:
    material = gate.model_dump(mode="json")
    material["readiness_gate_hash"] = None
    return canonical_json_hash(material)


def _check(
    *,
    check_id: str,
    passed: bool,
    message_ok: str,
    message_fail: str,
    severity: str = "ERROR",
    details: dict[str, Any] | None = None,
) -> KeetaSetInfoSubmitReadinessCheckV1:
    return KeetaSetInfoSubmitReadinessCheckV1(
        check_id=check_id,
        passed=passed,
        severity=severity,  # type: ignore[arg-type]
        message=message_ok if passed else message_fail,
        details=details or {},
    )


def _build_checks(
    *,
    payload: KeetaSetInfoAnchorPayloadV1,
    submit_plan: KeetaSetInfoSubmitPlanV1,
    max_payload_size_bytes: int,
    submit_endpoint_enabled: bool,
    private_keys_configured: bool,
    network_mode_enabled: bool,
) -> list[KeetaSetInfoSubmitReadinessCheckV1]:
    payload_validation = validate_keeta_set_info_anchor_payload(
        payload=payload,
        max_payload_size_bytes=max_payload_size_bytes,
    )
    planner_validation = validate_keeta_set_info_submit_plan(submit_plan=submit_plan)
    payload_size_ok = payload_validation.payload_size_bytes <= max_payload_size_bytes
    metadata_hash_exists = bool(payload.metadata_hash and str(payload.metadata_hash).startswith("sha256:"))
    safety = submit_plan.safety_flags
    planner_safety_flags_all_true = (
        safety.no_submit_performed
        and safety.local_only
        and safety.no_private_keys
        and safety.dry_run_only
        and safety.no_blockchain_write_performed
    )
    schema_versions_present = all(
        [
            bool(payload.schema_version),
            bool(submit_plan.schema_version),
            bool(submit_plan.status.schema_version),
            bool(submit_plan.preview.schema_version),
            bool(submit_plan.target.schema_version),
        ]
    )
    required_hashes_present = all(
        [
            str(payload.metadata_hash).startswith("sha256:"),
            str(submit_plan.source_payload_hash).startswith("sha256:"),
            str(submit_plan.source_metadata_hash).startswith("sha256:"),
            str(submit_plan.submit_plan_hash).startswith("sha256:"),
        ]
    )
    future_mapping_placeholders_resolved = all(
        [
            "[PLACEHOLDER]" not in submit_plan.preview.future_sdk_method,
            "[PLACEHOLDER]" not in submit_plan.preview.future_submit_mode,
            "[PLACEHOLDER]" not in submit_plan.preview.future_wallet_source,
        ]
    )

    return [
        _check(
            check_id="payload_valid",
            passed=payload_validation.valid,
            message_ok="Payload validation passed.",
            message_fail="Payload validation failed.",
            details={"errors": payload_validation.errors, "warnings": payload_validation.warnings},
        ),
        _check(
            check_id="planner_valid",
            passed=planner_validation.valid,
            message_ok="Planner validation passed.",
            message_fail="Planner validation failed.",
            details={"errors": planner_validation.errors, "warnings": planner_validation.warnings},
        ),
        _check(
            check_id="payload_size_within_limit",
            passed=payload_size_ok,
            message_ok="Payload size is within local readiness limit.",
            message_fail="Payload size exceeds local readiness limit.",
            details={
                "payload_size_bytes": payload_validation.payload_size_bytes,
                "max_payload_size_bytes": max_payload_size_bytes,
            },
        ),
        _check(
            check_id="metadata_hash_exists",
            passed=metadata_hash_exists,
            message_ok="Metadata hash is present.",
            message_fail="Metadata hash is missing or invalid.",
        ),
        _check(
            check_id="planner_safety_flags_all_true",
            passed=planner_safety_flags_all_true,
            message_ok="Planner safety flags are all true.",
            message_fail="Planner safety flags are not all true.",
        ),
        _check(
            check_id="no_submit_endpoint_enabled",
            passed=(not submit_endpoint_enabled),
            message_ok="Submit endpoint is disabled.",
            message_fail="Submit endpoint must be disabled for readiness gate v1.",
            details={"submit_endpoint_enabled": submit_endpoint_enabled},
        ),
        _check(
            check_id="target_network_placeholder_valid",
            passed=(submit_plan.target.network == DEFAULT_TARGET_NETWORK),
            message_ok="Target network placeholder is valid.",
            message_fail="Target network placeholder is invalid.",
            details={"target_network": submit_plan.target.network},
        ),
        _check(
            check_id="no_private_keys_configured",
            passed=(not private_keys_configured),
            message_ok="No private keys configured.",
            message_fail="Private key configuration must be disabled.",
            details={"private_keys_configured": private_keys_configured},
        ),
        _check(
            check_id="no_network_mode_enabled",
            passed=(not network_mode_enabled),
            message_ok="Network mode is disabled.",
            message_fail="Network mode must be disabled for local readiness gate.",
            details={"network_mode_enabled": network_mode_enabled},
        ),
        _check(
            check_id="schema_versions_present",
            passed=schema_versions_present,
            message_ok="Required schema versions are present.",
            message_fail="Missing required schema versions.",
        ),
        _check(
            check_id="required_hashes_present",
            passed=required_hashes_present,
            message_ok="Required hashes are present.",
            message_fail="Missing required hashes.",
        ),
        _check(
            check_id="future_mapping_placeholders_resolved",
            passed=future_mapping_placeholders_resolved,
            message_ok="Future mapping placeholders are resolved.",
            message_fail="Future mapping placeholders are unresolved.",
            severity="WARNING",
        ),
    ]


def _resolve_status(
    *,
    checks: list[KeetaSetInfoSubmitReadinessCheckV1],
    future_testnet_placeholder_enabled: bool,
) -> KeetaSetInfoSubmitReadinessStatusV1:
    check_by_id = {check.check_id: check for check in checks}
    errors: list[str] = []
    warnings: list[str] = []
    config_failed = False
    blocking_failed = False

    for check in checks:
        if check.passed:
            continue
        if check.severity == "WARNING":
            warnings.append(f"{check.check_id}: {check.message}")
            continue
        errors.append(f"{check.check_id}: {check.message}")
        if check.check_id in CONFIG_CHECK_IDS:
            config_failed = True
        else:
            blocking_failed = True

    placeholder_only = not check_by_id["future_mapping_placeholders_resolved"].passed
    if config_failed:
        status = "INVALID_CONFIGURATION"
    elif blocking_failed:
        status = "BLOCKED"
    elif placeholder_only:
        status = "PLACEHOLDER_ONLY"
    elif warnings:
        status = "REVIEW_REQUIRED"
    elif future_testnet_placeholder_enabled:
        status = "TESTNET_READY"
    else:
        status = "REVIEW_READY"

    review_ready = status in {"REVIEW_READY", "TESTNET_READY"}
    testnet_ready = status == "TESTNET_READY"
    valid = status not in {"BLOCKED", "INVALID_CONFIGURATION"}
    review_required = status == "REVIEW_REQUIRED"
    blocked = status in {"BLOCKED", "INVALID_CONFIGURATION"}
    return KeetaSetInfoSubmitReadinessStatusV1(
        status=status,  # type: ignore[arg-type]
        valid=valid,
        blocked=blocked,
        review_required=review_required,
        review_ready=review_ready,
        testnet_ready=testnet_ready,
        placeholder_only=(status == "PLACEHOLDER_ONLY"),
        errors=errors,
        warnings=warnings,
    )


def build_keeta_set_info_submit_readiness_gate(
    *,
    payload: KeetaSetInfoAnchorPayloadV1,
    submit_plan: KeetaSetInfoSubmitPlanV1,
    max_payload_size_bytes: int = DEFAULT_MAX_KEETA_SET_INFO_PAYLOAD_SIZE_BYTES,
    submit_endpoint_enabled: bool = False,
    private_keys_configured: bool = False,
    network_mode_enabled: bool = False,
    future_testnet_placeholder_enabled: bool = False,
    generated_at: datetime | None = None,
) -> KeetaSetInfoSubmitReadinessGateV1:
    ts = (generated_at or payload.generated_at).astimezone(UTC).replace(microsecond=0)
    checks = _build_checks(
        payload=payload,
        submit_plan=submit_plan,
        max_payload_size_bytes=max_payload_size_bytes,
        submit_endpoint_enabled=submit_endpoint_enabled,
        private_keys_configured=private_keys_configured,
        network_mode_enabled=network_mode_enabled,
    )
    status = _resolve_status(
        checks=checks,
        future_testnet_placeholder_enabled=future_testnet_placeholder_enabled,
    )
    gate = KeetaSetInfoSubmitReadinessGateV1(
        generated_at=ts,
        source_payload_schema_version=payload.schema_version,
        source_submit_plan_schema_version=submit_plan.schema_version,
        source_payload_hash=submit_plan.source_payload_hash,
        source_submit_plan_hash=submit_plan.submit_plan_hash,
        metadata_hash=payload.metadata_hash,
        payload_size_bytes=submit_plan.source_payload_size_bytes,
        max_payload_size_bytes=max_payload_size_bytes,
        future_testnet_placeholder_enabled=future_testnet_placeholder_enabled,
        checks=checks,
        status=status,
        readiness_gate_hash="sha256:pending",
    )
    gate.readiness_gate_hash = _compute_readiness_gate_hash(gate)
    return gate


def validate_keeta_set_info_submit_readiness_gate(
    *,
    readiness_gate: KeetaSetInfoSubmitReadinessGateV1,
) -> KeetaSetInfoSubmitReadinessStatusV1:
    errors: list[str] = []
    warnings: list[str] = []

    ids = [check.check_id for check in readiness_gate.checks]
    for check_id in REQUIRED_CHECK_IDS:
        if check_id not in ids:
            errors.append(f"missing required check: {check_id}")

    if readiness_gate.payload_size_bytes > readiness_gate.max_payload_size_bytes:
        errors.append("payload_size_bytes exceeds max_payload_size_bytes")
    if not readiness_gate.metadata_hash.startswith("sha256:"):
        errors.append("metadata_hash must start with sha256:")
    if not readiness_gate.source_payload_hash.startswith("sha256:"):
        errors.append("source_payload_hash must start with sha256:")
    if not readiness_gate.source_submit_plan_hash.startswith("sha256:"):
        errors.append("source_submit_plan_hash must start with sha256:")

    expected_hash = _compute_readiness_gate_hash(readiness_gate)
    if readiness_gate.readiness_gate_hash != expected_hash:
        errors.append("readiness_gate_hash mismatch")

    computed_status = _resolve_status(
        checks=readiness_gate.checks,
        future_testnet_placeholder_enabled=readiness_gate.future_testnet_placeholder_enabled,
    )
    if readiness_gate.status.status != computed_status.status:
        errors.append("status mismatch against deterministic check evaluation")
    if readiness_gate.status.valid != computed_status.valid:
        errors.append("valid flag mismatch against deterministic check evaluation")

    for warning in computed_status.warnings:
        if warning not in warnings:
            warnings.append(warning)

    if errors:
        # Validation-level integrity failures are always blocking.
        return KeetaSetInfoSubmitReadinessStatusV1(
            status="BLOCKED",
            valid=False,
            blocked=True,
            review_required=False,
            review_ready=False,
            testnet_ready=False,
            placeholder_only=False,
            errors=errors,
            warnings=warnings,
        )
    return computed_status


def build_keeta_set_info_submit_readiness_manifest(
    *,
    readiness_gate: KeetaSetInfoSubmitReadinessGateV1,
    validation: KeetaSetInfoSubmitReadinessStatusV1,
    readiness_gate_path: Path = DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_GATE_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoSubmitReadinessManifestV1:
    ts = (generated_at or readiness_gate.generated_at).astimezone(UTC).replace(microsecond=0)
    readiness_gate_size_bytes = _size_bytes(readiness_gate.model_dump(mode="json"))
    manifest_material = {
        "schema_version": "agent_arena.keeta_set_info_submit_readiness_manifest.v1",
        "readiness_gate_path": str(readiness_gate_path),
        "readiness_gate_hash": readiness_gate.readiness_gate_hash,
        "readiness_gate_size_bytes": readiness_gate_size_bytes,
        "status": validation.status,
        "valid": validation.valid,
        "source_payload_hash": readiness_gate.source_payload_hash,
        "source_submit_plan_hash": readiness_gate.source_submit_plan_hash,
    }
    return KeetaSetInfoSubmitReadinessManifestV1(
        generated_at=ts,
        readiness_gate_path=str(readiness_gate_path),
        readiness_gate_hash=readiness_gate.readiness_gate_hash,
        readiness_gate_size_bytes=readiness_gate_size_bytes,
        status=validation.status,
        valid=validation.valid,
        source_payload_hash=readiness_gate.source_payload_hash,
        source_submit_plan_hash=readiness_gate.source_submit_plan_hash,
        manifest_hash=canonical_json_hash(manifest_material),
    )


def export_keeta_set_info_submit_readiness_gate(
    *,
    readiness_gate: KeetaSetInfoSubmitReadinessGateV1,
    readiness_gate_path: Path = DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_GATE_PATH,
    manifest_path: Path = DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoSubmitReadinessBuildResultV1:
    validation = validate_keeta_set_info_submit_readiness_gate(
        readiness_gate=readiness_gate,
    )
    manifest = build_keeta_set_info_submit_readiness_manifest(
        readiness_gate=readiness_gate,
        validation=validation,
        readiness_gate_path=readiness_gate_path,
        generated_at=generated_at,
    )

    readiness_gate_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    readiness_gate_path.write_text(
        json.dumps(readiness_gate.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return KeetaSetInfoSubmitReadinessBuildResultV1(
        readiness_gate=readiness_gate,
        validation=validation,
        manifest=manifest,
    )
