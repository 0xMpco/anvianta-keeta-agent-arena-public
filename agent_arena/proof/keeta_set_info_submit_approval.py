from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.keeta_set_info_anchor_v1 import KeetaSetInfoAnchorPayloadV1
from agent_arena.contracts.keeta_set_info_submit_approval_v1 import (
    KeetaSetInfoSubmitApprovalArtifactV1,
    KeetaSetInfoSubmitApprovalBuildResultV1,
    KeetaSetInfoSubmitApprovalChecklistV1,
    KeetaSetInfoSubmitApprovalManifestV1,
    KeetaSetInfoSubmitApprovalStatusV1,
)
from agent_arena.contracts.keeta_set_info_submit_dry_run_v1 import KeetaSetInfoSubmitDryRunV1
from agent_arena.contracts.keeta_set_info_submit_planner_v1 import KeetaSetInfoSubmitPlanV1
from agent_arena.contracts.keeta_set_info_submit_readiness_gate_v1 import KeetaSetInfoSubmitReadinessGateV1
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.keeta_set_info_anchor import validate_keeta_set_info_anchor_payload
from agent_arena.proof.keeta_set_info_submit_dry_run import validate_keeta_set_info_submit_dry_run
from agent_arena.proof.keeta_set_info_submit_planner import validate_keeta_set_info_submit_plan
from agent_arena.proof.keeta_set_info_submit_readiness_gate import validate_keeta_set_info_submit_readiness_gate


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_ARTIFACT_PATH = (
    ROOT / "artifacts" / "keeta_set_info_submit_approval" / "keeta_set_info_submit_approval_artifact.json"
)
DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_MANIFEST_PATH = (
    ROOT / "artifacts" / "keeta_set_info_submit_approval" / "keeta_set_info_submit_approval_manifest.json"
)
DEFAULT_APPROVAL_NOTE_PLACEHOLDER = (
    "Human review required before any future guarded submit enablement. No submit performed in v1."
)


def _canonical_json_text(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _size_bytes(obj: Any) -> int:
    return len(_canonical_json_text(obj).encode("utf-8"))


def _compute_approval_artifact_hash(artifact: KeetaSetInfoSubmitApprovalArtifactV1) -> str:
    material = artifact.model_dump(mode="json")
    material["approval_artifact_hash"] = None
    return canonical_json_hash(material)


def _resolve_approval_status(
    *,
    checklist: KeetaSetInfoSubmitApprovalChecklistV1,
    readiness_status: str,
    dry_run_status: str,
    human_approval_required: bool,
    human_approved: bool,
    errors: list[str],
) -> KeetaSetInfoSubmitApprovalStatusV1:
    blocked = (
        readiness_status in {"BLOCKED", "INVALID_CONFIGURATION"}
        or dry_run_status in {"BLOCKED_BY_READINESS_GATE", "INVALID_PAYLOAD", "INVALID_PLAN"}
    )
    not_ready = readiness_status in {"REVIEW_REQUIRED", "PLACEHOLDER_ONLY"} or dry_run_status == "PLACEHOLDER_ONLY"
    if errors:
        blocked = True

    if blocked:
        status = "BLOCKED"
    elif human_approved and (not checklist.target_network_placeholder_valid or not checklist.sdk_method_preview_contains_set_info):
        status = "APPROVED_PLACEHOLDER_ONLY"
    elif checklist.dry_run_valid and dry_run_status == "DRY_RUN_READY":
        status = "APPROVAL_REQUIRED" if human_approval_required else "NOT_READY"
    elif not_ready:
        status = "NOT_READY"
    else:
        status = "NOT_READY"

    return KeetaSetInfoSubmitApprovalStatusV1(
        status=status,  # type: ignore[arg-type]
        valid=(status == "APPROVAL_REQUIRED"),
        blocked=(status == "BLOCKED"),
        approval_required=(status == "APPROVAL_REQUIRED"),
        not_ready=(status == "NOT_READY"),
        errors=errors,
        warnings=[],
    )


def build_keeta_set_info_submit_approval_artifact(
    *,
    payload: KeetaSetInfoAnchorPayloadV1,
    submit_plan: KeetaSetInfoSubmitPlanV1,
    readiness_gate: KeetaSetInfoSubmitReadinessGateV1,
    dry_run: KeetaSetInfoSubmitDryRunV1,
    generated_at: datetime | None = None,
    human_approval_required: bool = True,
    human_approved: bool = False,
    approval_note_placeholder: str = DEFAULT_APPROVAL_NOTE_PLACEHOLDER,
) -> KeetaSetInfoSubmitApprovalArtifactV1:
    ts = (generated_at or dry_run.generated_at).astimezone(UTC).replace(microsecond=0)
    payload_validation = validate_keeta_set_info_anchor_payload(payload=payload)
    plan_validation = validate_keeta_set_info_submit_plan(submit_plan=submit_plan)
    readiness_validation = validate_keeta_set_info_submit_readiness_gate(readiness_gate=readiness_gate)
    dry_run_validation = validate_keeta_set_info_submit_dry_run(dry_run=dry_run)

    hashes_present = all(
        [
            submit_plan.source_payload_hash.startswith("sha256:"),
            payload.metadata_hash.startswith("sha256:"),
            submit_plan.submit_plan_hash.startswith("sha256:"),
            readiness_gate.readiness_gate_hash.startswith("sha256:"),
            dry_run.dry_run_hash.startswith("sha256:"),
        ]
    )
    safety_flags = {
        "no_submit_performed": bool(
            dry_run.no_submit_performed and submit_plan.safety_flags.no_submit_performed and dry_run.preview_only
        ),
        "no_network_call_performed": bool(dry_run.no_network_call_performed),
        "no_blockchain_write_performed": bool(dry_run.no_blockchain_write_performed),
        "no_private_key_required": bool(dry_run.no_private_key_required and submit_plan.safety_flags.no_private_keys),
        "preview_only": bool(dry_run.preview_only and submit_plan.safety_flags.dry_run_only),
    }
    safety_flags_all_true = all(safety_flags.values())
    checklist = KeetaSetInfoSubmitApprovalChecklistV1(
        payload_valid=payload_validation.valid,
        submit_plan_valid=plan_validation.valid,
        readiness_gate_valid=readiness_validation.valid,
        dry_run_valid=dry_run_validation.valid,
        hashes_present=hashes_present,
        safety_flags_all_true=safety_flags_all_true,
        target_network_placeholder_valid=(dry_run.preview.target_network == "KEETA_TESTNET_PLACEHOLDER"),
        sdk_method_preview_contains_set_info=("setinfo" in dry_run.preview.sdk_method.lower()),
        no_submit_performed=safety_flags["no_submit_performed"],
    )
    errors: list[str] = []
    warnings: list[str] = []
    if not checklist.payload_valid:
        errors.append("payload validation failed")
        warnings.extend(payload_validation.errors)
    if not checklist.submit_plan_valid:
        errors.append("submit plan validation failed")
        warnings.extend(plan_validation.errors)
    if not checklist.readiness_gate_valid:
        warnings.extend(readiness_validation.errors)
    if not checklist.dry_run_valid:
        warnings.extend(dry_run_validation.errors)
    if not checklist.hashes_present:
        errors.append("required hashes are missing or malformed")
    if not checklist.safety_flags_all_true:
        errors.append("safety flags must all be true")
    if not human_approval_required:
        errors.append("human_approval_required must be true for approval artifact v1")

    status = _resolve_approval_status(
        checklist=checklist,
        readiness_status=readiness_gate.status.status,
        dry_run_status=dry_run.status.status,
        human_approval_required=human_approval_required,
        human_approved=human_approved,
        errors=errors,
    ).model_copy(update={"warnings": list(dict.fromkeys(warnings))})

    artifact = KeetaSetInfoSubmitApprovalArtifactV1(
        artifact_id=f"keeta-set-info-approval:{dry_run.dry_run_hash}",
        created_at=ts,
        payload_hash=submit_plan.source_payload_hash,
        metadata_hash=payload.metadata_hash,
        submit_plan_hash=submit_plan.submit_plan_hash,
        readiness_gate_hash=readiness_gate.readiness_gate_hash,
        dry_run_hash=dry_run.dry_run_hash,
        readiness_status=readiness_gate.status.status,
        dry_run_status=dry_run.status.status,
        target_network=dry_run.preview.target_network,
        sdk_method_preview=dry_run.preview.sdk_method,
        safety_flags=safety_flags,
        warnings=list(dict.fromkeys([*dry_run.status.warnings, *warnings])),
        checklist=checklist,
        human_approval_required=human_approval_required,
        human_approved=human_approved,
        approval_note_placeholder=approval_note_placeholder,
        no_submit_performed=True,
        status=status,
        approval_artifact_hash="sha256:pending",
    )
    artifact.approval_artifact_hash = _compute_approval_artifact_hash(artifact)
    return artifact


def validate_keeta_set_info_submit_approval_artifact(
    *,
    artifact: KeetaSetInfoSubmitApprovalArtifactV1,
) -> KeetaSetInfoSubmitApprovalStatusV1:
    errors: list[str] = []
    warnings: list[str] = []

    if not artifact.payload_hash.startswith("sha256:"):
        errors.append("payload_hash must start with sha256:")
    if not artifact.metadata_hash.startswith("sha256:"):
        errors.append("metadata_hash must start with sha256:")
    if not artifact.submit_plan_hash.startswith("sha256:"):
        errors.append("submit_plan_hash must start with sha256:")
    if not artifact.readiness_gate_hash.startswith("sha256:"):
        errors.append("readiness_gate_hash must start with sha256:")
    if not artifact.dry_run_hash.startswith("sha256:"):
        errors.append("dry_run_hash must start with sha256:")

    if not artifact.human_approval_required:
        errors.append("human_approval_required must be true")
    if artifact.human_approved:
        warnings.append("human_approved is true; approval mutation endpoint is not part of v1")
    if not artifact.no_submit_performed:
        errors.append("no_submit_performed must be true")
    if "setinfo" not in artifact.sdk_method_preview.lower():
        errors.append("sdk_method_preview must contain setInfo")

    if not artifact.safety_flags.get("no_submit_performed", False):
        errors.append("safety_flags.no_submit_performed must be true")
    if not artifact.safety_flags.get("no_network_call_performed", False):
        errors.append("safety_flags.no_network_call_performed must be true")
    if not artifact.safety_flags.get("no_blockchain_write_performed", False):
        errors.append("safety_flags.no_blockchain_write_performed must be true")
    if not artifact.safety_flags.get("no_private_key_required", False):
        errors.append("safety_flags.no_private_key_required must be true")
    if not artifact.safety_flags.get("preview_only", False):
        errors.append("safety_flags.preview_only must be true")

    expected_hash = _compute_approval_artifact_hash(artifact)
    if artifact.approval_artifact_hash != expected_hash:
        errors.append("approval_artifact_hash mismatch")

    computed = _resolve_approval_status(
        checklist=artifact.checklist,
        readiness_status=artifact.readiness_status,
        dry_run_status=artifact.dry_run_status,
        human_approval_required=artifact.human_approval_required,
        human_approved=artifact.human_approved,
        errors=errors,
    )
    if artifact.status.status != computed.status:
        errors.append("status mismatch against deterministic approval classification")

    if errors:
        return KeetaSetInfoSubmitApprovalStatusV1(
            status="BLOCKED",
            valid=False,
            blocked=True,
            approval_required=False,
            not_ready=False,
            errors=errors,
            warnings=list(dict.fromkeys([*artifact.status.warnings, *warnings])),
        )
    return computed.model_copy(update={"warnings": list(dict.fromkeys([*artifact.status.warnings, *warnings]))})


def build_keeta_set_info_submit_approval_manifest(
    *,
    artifact: KeetaSetInfoSubmitApprovalArtifactV1,
    validation: KeetaSetInfoSubmitApprovalStatusV1,
    artifact_path: Path = DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_ARTIFACT_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoSubmitApprovalManifestV1:
    ts = (generated_at or artifact.created_at).astimezone(UTC).replace(microsecond=0)
    artifact_size_bytes = _size_bytes(artifact.model_dump(mode="json"))
    manifest_material = {
        "schema_version": "agent_arena.keeta_set_info_submit_approval_manifest.v1",
        "artifact_path": str(artifact_path),
        "approval_artifact_hash": artifact.approval_artifact_hash,
        "artifact_size_bytes": artifact_size_bytes,
        "status": validation.status,
        "valid": validation.valid,
        "payload_hash": artifact.payload_hash,
        "submit_plan_hash": artifact.submit_plan_hash,
        "readiness_gate_hash": artifact.readiness_gate_hash,
        "dry_run_hash": artifact.dry_run_hash,
    }
    return KeetaSetInfoSubmitApprovalManifestV1(
        generated_at=ts,
        artifact_path=str(artifact_path),
        approval_artifact_hash=artifact.approval_artifact_hash,
        artifact_size_bytes=artifact_size_bytes,
        status=validation.status,
        valid=validation.valid,
        payload_hash=artifact.payload_hash,
        submit_plan_hash=artifact.submit_plan_hash,
        readiness_gate_hash=artifact.readiness_gate_hash,
        dry_run_hash=artifact.dry_run_hash,
        manifest_hash=canonical_json_hash(manifest_material),
    )


def export_keeta_set_info_submit_approval_artifact(
    *,
    artifact: KeetaSetInfoSubmitApprovalArtifactV1,
    artifact_path: Path = DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_ARTIFACT_PATH,
    manifest_path: Path = DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> KeetaSetInfoSubmitApprovalBuildResultV1:
    validation = validate_keeta_set_info_submit_approval_artifact(artifact=artifact)
    manifest = build_keeta_set_info_submit_approval_manifest(
        artifact=artifact,
        validation=validation,
        artifact_path=artifact_path,
        generated_at=generated_at,
    )

    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    artifact_path.write_text(
        json.dumps(artifact.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return KeetaSetInfoSubmitApprovalBuildResultV1(
        artifact=artifact,
        validation=validation,
        manifest=manifest,
    )
