from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.keeta_set_info_anchor_v1 import KeetaSetInfoAnchorPayloadV1
from agent_arena.contracts.keeta_set_info_submit_dry_run_v1 import (
    KeetaSetInfoSubmitDryRunBuildResultV1,
    KeetaSetInfoSubmitDryRunManifestV1,
    KeetaSetInfoSubmitDryRunPreviewV1,
    KeetaSetInfoSubmitDryRunStatusV1,
    KeetaSetInfoSubmitDryRunV1,
)
from agent_arena.contracts.keeta_set_info_submit_planner_v1 import KeetaSetInfoSubmitPlanV1
from agent_arena.contracts.keeta_set_info_submit_readiness_gate_v1 import KeetaSetInfoSubmitReadinessGateV1
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.keeta_set_info_anchor import validate_keeta_set_info_anchor_payload
from agent_arena.proof.keeta_set_info_submit_planner import validate_keeta_set_info_submit_plan
from agent_arena.proof.keeta_set_info_submit_readiness_gate import validate_keeta_set_info_submit_readiness_gate


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_PATH = (
    ROOT / "artifacts" / "keeta_set_info_submit_dry_run" / "keeta_set_info_submit_dry_run.json"
)
DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_MANIFEST_PATH = (
    ROOT / "artifacts" / "keeta_set_info_submit_dry_run" / "keeta_set_info_submit_dry_run_manifest.json"
)
NON_SUBMIT_REASONS = [
    "No submit endpoint in dry-run adapter v1",
    "No network call performed",
    "No blockchain write performed",
    "Preview only",
]


def _canonical_json_text(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _size_bytes(obj: Any) -> int:
    return len(_canonical_json_text(obj).encode("utf-8"))


def _compute_dry_run_hash(dry_run: KeetaSetInfoSubmitDryRunV1) -> str:
    material = dry_run.model_dump(mode="json")
    material["dry_run_hash"] = None
    return canonical_json_hash(material)


def _resolve_status(
    *,
    payload_valid: bool,
    plan_valid: bool,
    readiness_status: str,
    errors: list[str],
) -> tuple[str, bool, bool, bool]:
    if not payload_valid:
        return ("INVALID_PAYLOAD", False, False, False)
    if not plan_valid:
        return ("INVALID_PLAN", False, False, False)
    if readiness_status in {"BLOCKED", "INVALID_CONFIGURATION"}:
        return ("BLOCKED_BY_READINESS_GATE", False, True, False)
    if readiness_status == "PLACEHOLDER_ONLY":
        return ("PLACEHOLDER_ONLY", False, False, False)
    if readiness_status in {"REVIEW_READY", "TESTNET_READY"} and not errors:
        return ("DRY_RUN_READY", True, False, True)
    return ("PLACEHOLDER_ONLY", False, False, False)


def build_keeta_set_info_submit_dry_run(
    *,
    payload: KeetaSetInfoAnchorPayloadV1,
    submit_plan: KeetaSetInfoSubmitPlanV1,
    readiness_gate: KeetaSetInfoSubmitReadinessGateV1,
    generated_at: datetime | None = None,
) -> KeetaSetInfoSubmitDryRunV1:
    ts = (generated_at or readiness_gate.generated_at).astimezone(UTC).replace(microsecond=0)
    payload_validation = validate_keeta_set_info_anchor_payload(payload=payload)
    plan_validation = validate_keeta_set_info_submit_plan(submit_plan=submit_plan)
    readiness_validation = validate_keeta_set_info_submit_readiness_gate(readiness_gate=readiness_gate)

    errors: list[str] = []
    warnings: list[str] = []
    if not payload_validation.valid:
        errors.extend(payload_validation.errors)
    if not plan_validation.valid:
        errors.extend(plan_validation.errors)
    if readiness_validation.status in {"BLOCKED", "INVALID_CONFIGURATION"}:
        errors.extend(readiness_validation.errors)
    if readiness_validation.status in {"REVIEW_REQUIRED", "PLACEHOLDER_ONLY"}:
        warnings.extend(readiness_validation.warnings)
        warnings.append(f"readiness gate status is {readiness_validation.status}")

    status_value, dry_run_ready, blocked_by_gate, allow_testnet_submit_review = _resolve_status(
        payload_valid=payload_validation.valid,
        plan_valid=plan_validation.valid,
        readiness_status=readiness_validation.status,
        errors=errors,
    )

    status = KeetaSetInfoSubmitDryRunStatusV1(
        status=status_value,  # type: ignore[arg-type]
        valid=(len(errors) == 0 and dry_run_ready),
        dry_run_ready=dry_run_ready,
        blocked_by_readiness_gate=blocked_by_gate,
        allow_future_testnet_submit_review=allow_testnet_submit_review,
        errors=errors,
        warnings=list(dict.fromkeys(warnings)),
    )
    dry_run = KeetaSetInfoSubmitDryRunV1(
        generated_at=ts,
        source_payload_schema_version=payload.schema_version,
        source_submit_plan_schema_version=submit_plan.schema_version,
        source_readiness_gate_schema_version=readiness_gate.schema_version,
        source_payload_hash=submit_plan.source_payload_hash,
        source_submit_plan_hash=submit_plan.submit_plan_hash,
        source_readiness_gate_hash=readiness_gate.readiness_gate_hash,
        status=status,
        preview=KeetaSetInfoSubmitDryRunPreviewV1(
            payload_field="metadata (info field placeholder)",
            metadata_payload=payload.model_dump(mode="json"),
            readiness_gate_status=readiness_validation.status,
            allow_future_testnet_submit_review=allow_testnet_submit_review,
            reasons_submit_not_performed=list(NON_SUBMIT_REASONS),
        ),
        dry_run_hash="sha256:pending",
    )
    dry_run.dry_run_hash = _compute_dry_run_hash(dry_run)
    return dry_run


def validate_keeta_set_info_submit_dry_run(*, dry_run: KeetaSetInfoSubmitDryRunV1) -> KeetaSetInfoSubmitDryRunStatusV1:
    errors: list[str] = []
    warnings: list[str] = []

    if not dry_run.source_payload_hash.startswith("sha256:"):
        errors.append("source_payload_hash must start with sha256:")
    if not dry_run.source_submit_plan_hash.startswith("sha256:"):
        errors.append("source_submit_plan_hash must start with sha256:")
    if not dry_run.source_readiness_gate_hash.startswith("sha256:"):
        errors.append("source_readiness_gate_hash must start with sha256:")

    if dry_run.preview.sdk_method != "setInfo":
        errors.append("sdk_method must be setInfo")
    if "setInfo".lower() not in dry_run.preview.sdk_method.lower():
        errors.append("sdk_method preview must contain setInfo")
    if dry_run.preview.target_network != "KEETA_TESTNET_PLACEHOLDER":
        errors.append("target_network must be KEETA_TESTNET_PLACEHOLDER")
    if dry_run.preview.submit_mode != "FUTURE_GUARDED_TESTNET_SUBMIT":
        errors.append("submit_mode must be FUTURE_GUARDED_TESTNET_SUBMIT")

    if not dry_run.no_submit_performed:
        errors.append("no_submit_performed must be true")
    if not dry_run.no_network_call_performed:
        errors.append("no_network_call_performed must be true")
    if not dry_run.no_blockchain_write_performed:
        errors.append("no_blockchain_write_performed must be true")
    if not dry_run.no_private_key_required:
        errors.append("no_private_key_required must be true")
    if not dry_run.preview_only:
        errors.append("preview_only must be true")

    expected_hash = _compute_dry_run_hash(dry_run)
    if dry_run.dry_run_hash != expected_hash:
        errors.append("dry_run_hash mismatch")

    for reason in NON_SUBMIT_REASONS:
        if reason not in dry_run.preview.reasons_submit_not_performed:
            warnings.append(f"missing non-submit reason: {reason}")

    status = dry_run.status.status
    valid = len(errors) == 0 and status == "DRY_RUN_READY"
    return KeetaSetInfoSubmitDryRunStatusV1(
        status=status,
        valid=valid,
        dry_run_ready=(status == "DRY_RUN_READY" and len(errors) == 0),
        blocked_by_readiness_gate=(status == "BLOCKED_BY_READINESS_GATE"),
        allow_future_testnet_submit_review=dry_run.status.allow_future_testnet_submit_review,
        errors=errors,
        warnings=warnings,
    )


def build_keeta_set_info_submit_dry_run_manifest(
    *,
    dry_run: KeetaSetInfoSubmitDryRunV1,
    validation: KeetaSetInfoSubmitDryRunStatusV1,
    dry_run_path: Path = DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoSubmitDryRunManifestV1:
    ts = (generated_at or dry_run.generated_at).astimezone(UTC).replace(microsecond=0)
    dry_run_size_bytes = _size_bytes(dry_run.model_dump(mode="json"))
    manifest_material = {
        "schema_version": "agent_arena.keeta_set_info_submit_dry_run_manifest.v1",
        "dry_run_path": str(dry_run_path),
        "dry_run_hash": dry_run.dry_run_hash,
        "dry_run_size_bytes": dry_run_size_bytes,
        "status": validation.status,
        "valid": validation.valid,
        "source_payload_hash": dry_run.source_payload_hash,
        "source_submit_plan_hash": dry_run.source_submit_plan_hash,
        "source_readiness_gate_hash": dry_run.source_readiness_gate_hash,
    }
    return KeetaSetInfoSubmitDryRunManifestV1(
        generated_at=ts,
        dry_run_path=str(dry_run_path),
        dry_run_hash=dry_run.dry_run_hash,
        dry_run_size_bytes=dry_run_size_bytes,
        status=validation.status,
        valid=validation.valid,
        source_payload_hash=dry_run.source_payload_hash,
        source_submit_plan_hash=dry_run.source_submit_plan_hash,
        source_readiness_gate_hash=dry_run.source_readiness_gate_hash,
        manifest_hash=canonical_json_hash(manifest_material),
    )


def export_keeta_set_info_submit_dry_run(
    *,
    dry_run: KeetaSetInfoSubmitDryRunV1,
    dry_run_path: Path = DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_PATH,
    manifest_path: Path = DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoSubmitDryRunBuildResultV1:
    validation = validate_keeta_set_info_submit_dry_run(dry_run=dry_run)
    manifest = build_keeta_set_info_submit_dry_run_manifest(
        dry_run=dry_run,
        validation=validation,
        dry_run_path=dry_run_path,
        generated_at=generated_at,
    )

    dry_run_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    dry_run_path.write_text(
        json.dumps(dry_run.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return KeetaSetInfoSubmitDryRunBuildResultV1(
        dry_run=dry_run,
        validation=validation,
        manifest=manifest,
    )
