from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.keeta_set_info_anchor_v1 import KeetaSetInfoAnchorPayloadV1
from agent_arena.contracts.keeta_set_info_submit_planner_v1 import (
    KeetaSetInfoSubmitPlanManifestV1,
    KeetaSetInfoSubmitPlannerBuildResultV1,
    KeetaSetInfoSubmitPlanStatusV1,
    KeetaSetInfoSubmitPlanV1,
    KeetaSetInfoSubmitPreviewV1,
    KeetaSetInfoSubmitSafetyFlagsV1,
    KeetaSetInfoSubmitTargetV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.keeta_set_info_anchor import (
    DEFAULT_MAX_KEETA_SET_INFO_PAYLOAD_SIZE_BYTES,
    validate_keeta_set_info_anchor_payload,
)


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_PATH = (
    ROOT / "artifacts" / "keeta_set_info_submit_planner" / "keeta_set_info_submit_plan.json"
)
DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_MANIFEST_PATH = (
    ROOT / "artifacts" / "keeta_set_info_submit_planner" / "keeta_set_info_submit_plan_manifest.json"
)
DEFAULT_TARGET_NETWORK = "KEETA_TESTNET_PLACEHOLDER"
DEFAULT_FUTURE_SDK_METHOD = "UserClient.setInfo(metadata) [PLACEHOLDER]"
DEFAULT_FUTURE_SUBMIT_MODE = "GUARDED_SET_INFO_SUBMIT_V1 [PLACEHOLDER]"
DEFAULT_FUTURE_WALLET_SOURCE = "LOCAL_ONLY_NO_WALLET [PLACEHOLDER]"
REQUIRED_WARNINGS = ["No blockchain write performed", "Preview only"]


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


def _compute_submit_plan_hash(plan: KeetaSetInfoSubmitPlanV1) -> str:
    material = plan.model_dump(mode="json")
    material["submit_plan_hash"] = None
    return canonical_json_hash(material)


def _resolve_status(
    *,
    payload_valid: bool,
    safety_ok: bool,
    ready_for_testnet_review: bool,
    errors: list[str],
) -> tuple[str, bool, bool, str]:
    if not payload_valid:
        return ("INVALID_PAYLOAD", False, False, "NOT_READY")
    if not safety_ok:
        return ("BLOCKED_BY_SAFETY_RULE", False, False, "NOT_READY")
    if errors:
        return ("BLOCKED_BY_SAFETY_RULE", False, False, "NOT_READY")
    if ready_for_testnet_review:
        return ("READY_FOR_TESTNET_REVIEW", True, True, "READY_FOR_TESTNET_REVIEW")
    return ("DRY_RUN_READY", True, False, "DRY_RUN_READY")


def build_keeta_set_info_submit_plan(
    *,
    payload: KeetaSetInfoAnchorPayloadV1,
    max_payload_size_bytes: int = DEFAULT_MAX_KEETA_SET_INFO_PAYLOAD_SIZE_BYTES,
    generated_at: datetime | None = None,
    future_sdk_method: str = DEFAULT_FUTURE_SDK_METHOD,
    future_submit_mode: str = DEFAULT_FUTURE_SUBMIT_MODE,
    future_wallet_source: str = DEFAULT_FUTURE_WALLET_SOURCE,
) -> KeetaSetInfoSubmitPlanV1:
    ts = (generated_at or payload.generated_at).astimezone(UTC).replace(microsecond=0)
    payload_validation = validate_keeta_set_info_anchor_payload(
        payload=payload,
        max_payload_size_bytes=max_payload_size_bytes,
    )
    payload_obj = payload.model_dump(mode="json")
    safety_flags = KeetaSetInfoSubmitSafetyFlagsV1()
    safety_ok = (
        safety_flags.no_submit_performed
        and safety_flags.local_only
        and safety_flags.no_private_keys
        and safety_flags.dry_run_only
        and safety_flags.no_blockchain_write_performed
    )
    status_value, dry_run_ready, ready_for_testnet_review, estimated_submit_readiness = _resolve_status(
        payload_valid=payload_validation.valid,
        safety_ok=safety_ok,
        ready_for_testnet_review=False,
        errors=[],
    )
    status = KeetaSetInfoSubmitPlanStatusV1(
        status=status_value,  # type: ignore[arg-type]
        valid=(payload_validation.valid and safety_ok),
        dry_run_ready=dry_run_ready,
        ready_for_testnet_review=ready_for_testnet_review,
        estimated_submit_readiness=estimated_submit_readiness,  # type: ignore[arg-type]
        errors=list(payload_validation.errors),
        warnings=list(dict.fromkeys([*payload_validation.warnings, *REQUIRED_WARNINGS])),
    )
    plan = KeetaSetInfoSubmitPlanV1(
        created_at=ts,
        source_payload_schema_version=payload.schema_version,
        source_payload_hash=canonical_json_hash(payload_obj),
        source_metadata_hash=payload.metadata_hash,
        source_payload_size_bytes=payload_validation.payload_size_bytes,
        payload_validation=payload_validation,
        status=status,
        target=KeetaSetInfoSubmitTargetV1(network=DEFAULT_TARGET_NETWORK),
        safety_flags=safety_flags,
        preview=KeetaSetInfoSubmitPreviewV1(
            would_submit_payload=payload_obj,
            estimated_payload_size_bytes=payload_validation.payload_size_bytes,
            future_sdk_method=future_sdk_method,
            future_submit_mode=future_submit_mode,
            future_wallet_source=future_wallet_source,
            warnings=list(REQUIRED_WARNINGS),
        ),
        submit_plan_hash="sha256:pending",
    )
    plan.submit_plan_hash = _compute_submit_plan_hash(plan)
    return plan


def validate_keeta_set_info_submit_plan(*, submit_plan: KeetaSetInfoSubmitPlanV1) -> KeetaSetInfoSubmitPlanStatusV1:
    errors: list[str] = []
    warnings: list[str] = []

    safety = submit_plan.safety_flags
    if not safety.no_submit_performed:
        errors.append("safety rule violation: no_submit_performed must be true")
    if not safety.local_only:
        errors.append("safety rule violation: local_only must be true")
    if not safety.no_private_keys:
        errors.append("safety rule violation: no_private_keys must be true")
    if not safety.dry_run_only:
        errors.append("safety rule violation: dry_run_only must be true")
    if not safety.no_blockchain_write_performed:
        errors.append("safety rule violation: no_blockchain_write_performed must be true")

    if submit_plan.target.network != DEFAULT_TARGET_NETWORK:
        errors.append("target network must remain KEETA_TESTNET_PLACEHOLDER in planner v1")

    if submit_plan.preview.estimated_payload_size_bytes <= 0:
        errors.append("estimated payload size must be greater than zero")
    if submit_plan.preview.estimated_payload_size_bytes != submit_plan.source_payload_size_bytes:
        warnings.append("estimated payload size differs from source payload size")

    for warning in REQUIRED_WARNINGS:
        if warning not in submit_plan.preview.warnings:
            errors.append(f"missing required preview warning: {warning}")

    payload_obj = submit_plan.preview.would_submit_payload
    expected_source_hash = canonical_json_hash(payload_obj)
    if submit_plan.source_payload_hash != expected_source_hash:
        errors.append("source_payload_hash mismatch")

    try:
        payload_contract = KeetaSetInfoAnchorPayloadV1.model_validate(payload_obj)
        payload_validation = validate_keeta_set_info_anchor_payload(
            payload=payload_contract,
            max_payload_size_bytes=submit_plan.payload_validation.max_payload_size_bytes,
        )
    except Exception as exc:  # pragma: no cover - defensive path
        payload_validation = submit_plan.payload_validation
        errors.append(f"payload could not be validated against anchor contract: {exc}")

    if payload_validation.valid != submit_plan.payload_validation.valid:
        errors.append("payload validation validity mismatch")

    if submit_plan.source_metadata_hash != payload_obj.get("metadata_hash"):
        errors.append("source_metadata_hash does not match payload metadata_hash")

    expected_submit_plan_hash = _compute_submit_plan_hash(submit_plan)
    if submit_plan.submit_plan_hash != expected_submit_plan_hash:
        errors.append("submit_plan_hash mismatch")

    if _contains_secret_marker(submit_plan.preview.would_submit_payload):
        errors.append("submit plan appears to include sensitive secret-like markers")

    safety_ok = (
        safety.no_submit_performed
        and safety.local_only
        and safety.no_private_keys
        and safety.dry_run_only
        and safety.no_blockchain_write_performed
    )
    status_value, dry_run_ready, ready_for_testnet_review, estimated_submit_readiness = _resolve_status(
        payload_valid=payload_validation.valid,
        safety_ok=safety_ok,
        ready_for_testnet_review=False,
        errors=errors,
    )
    return KeetaSetInfoSubmitPlanStatusV1(
        status=status_value,  # type: ignore[arg-type]
        valid=(len(errors) == 0 and payload_validation.valid and safety_ok),
        dry_run_ready=dry_run_ready,
        ready_for_testnet_review=ready_for_testnet_review,
        estimated_submit_readiness=estimated_submit_readiness,  # type: ignore[arg-type]
        errors=errors,
        warnings=list(dict.fromkeys([*submit_plan.status.warnings, *warnings])),
    )


def build_keeta_set_info_submit_plan_manifest(
    *,
    submit_plan: KeetaSetInfoSubmitPlanV1,
    validation: KeetaSetInfoSubmitPlanStatusV1,
    submit_plan_path: Path = DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoSubmitPlanManifestV1:
    ts = (generated_at or submit_plan.created_at).astimezone(UTC).replace(microsecond=0)
    submit_plan_size_bytes = _size_bytes(submit_plan.model_dump(mode="json"))
    manifest_material = {
        "schema_version": "agent_arena.keeta_set_info_submit_plan_manifest.v1",
        "submit_plan_path": str(submit_plan_path),
        "submit_plan_hash": submit_plan.submit_plan_hash,
        "submit_plan_size_bytes": submit_plan_size_bytes,
        "status": validation.status,
        "dry_run_ready": validation.dry_run_ready,
        "target_network": submit_plan.target.network,
        "source_payload_hash": submit_plan.source_payload_hash,
    }
    return KeetaSetInfoSubmitPlanManifestV1(
        generated_at=ts,
        submit_plan_path=str(submit_plan_path),
        submit_plan_hash=submit_plan.submit_plan_hash,
        submit_plan_size_bytes=submit_plan_size_bytes,
        status=validation.status,
        dry_run_ready=validation.dry_run_ready,
        target_network=submit_plan.target.network,
        source_payload_hash=submit_plan.source_payload_hash,
        manifest_hash=canonical_json_hash(manifest_material),
    )


def export_keeta_set_info_submit_plan(
    *,
    submit_plan: KeetaSetInfoSubmitPlanV1,
    submit_plan_path: Path = DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_PATH,
    manifest_path: Path = DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoSubmitPlannerBuildResultV1:
    validation = validate_keeta_set_info_submit_plan(submit_plan=submit_plan)
    manifest = build_keeta_set_info_submit_plan_manifest(
        submit_plan=submit_plan,
        validation=validation,
        submit_plan_path=submit_plan_path,
        generated_at=generated_at,
    )

    submit_plan_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    submit_plan_path.write_text(
        json.dumps(submit_plan.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return KeetaSetInfoSubmitPlannerBuildResultV1(
        submit_plan=submit_plan,
        validation=validation,
        manifest=manifest,
    )
