from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.keeta_set_info_anchor_v1 import KeetaSetInfoAnchorPayloadV1
from agent_arena.contracts.keeta_set_info_submit_approval_v1 import KeetaSetInfoSubmitApprovalArtifactV1
from agent_arena.contracts.keeta_set_info_submit_dry_run_v1 import KeetaSetInfoSubmitDryRunV1
from agent_arena.contracts.keeta_set_info_submit_planner_v1 import KeetaSetInfoSubmitPlanV1
from agent_arena.contracts.keeta_set_info_submit_readiness_gate_v1 import KeetaSetInfoSubmitReadinessGateV1
from agent_arena.contracts.proof_anchor_governance_bundle_v1 import (
    ProofAnchorGovernanceBuildResultV1,
    ProofAnchorGovernanceBundleV1,
    ProofAnchorGovernanceManifestV1,
    ProofAnchorGovernanceSafetySummaryV1,
    ProofAnchorGovernanceStatusV1,
    ProofAnchorGovernanceSummaryV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.keeta_set_info_anchor import validate_keeta_set_info_anchor_payload
from agent_arena.proof.keeta_set_info_submit_approval import validate_keeta_set_info_submit_approval_artifact
from agent_arena.proof.keeta_set_info_submit_dry_run import validate_keeta_set_info_submit_dry_run
from agent_arena.proof.keeta_set_info_submit_planner import validate_keeta_set_info_submit_plan
from agent_arena.proof.keeta_set_info_submit_readiness_gate import validate_keeta_set_info_submit_readiness_gate


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROOF_ANCHOR_GOVERNANCE_BUNDLE_PATH = (
    ROOT / "artifacts" / "proof_anchor_governance_bundle" / "proof_anchor_governance_bundle.json"
)
DEFAULT_PROOF_ANCHOR_GOVERNANCE_MANIFEST_PATH = (
    ROOT / "artifacts" / "proof_anchor_governance_bundle" / "proof_anchor_governance_bundle_manifest.json"
)


def _canonical_json_text(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _size_bytes(obj: Any) -> int:
    return len(_canonical_json_text(obj).encode("utf-8"))


def _compute_governance_bundle_hash(bundle: ProofAnchorGovernanceBundleV1) -> str:
    material = bundle.model_dump(mode="json")
    material["governance_bundle_hash"] = None
    return canonical_json_hash(material)


def _resolve_governance_status(
    *,
    summary: ProofAnchorGovernanceSummaryV1,
    safety_summary: ProofAnchorGovernanceSafetySummaryV1,
    explicit_testnet_review_placeholder_enabled: bool,
    errors: list[str],
    warnings: list[str],
) -> ProofAnchorGovernanceStatusV1:
    readiness_status = summary.readiness_status
    dry_run_status = summary.dry_run_status
    approval_status = summary.approval_status
    placeholders = (
        readiness_status == "PLACEHOLDER_ONLY"
        or dry_run_status == "PLACEHOLDER_ONLY"
        or approval_status in {"NOT_READY", "APPROVED_PLACEHOLDER_ONLY"}
    )
    blocked = (
        readiness_status in {"BLOCKED", "INVALID_CONFIGURATION"}
        or dry_run_status in {"BLOCKED_BY_READINESS_GATE", "INVALID_PAYLOAD", "INVALID_PLAN"}
        or approval_status == "BLOCKED"
        or not all(safety_summary.model_dump(mode="json").values())
        or bool(errors)
    )
    if blocked:
        status = "BLOCKED"
    elif placeholders:
        status = "PLACEHOLDER_ONLY"
    elif dry_run_status == "DRY_RUN_READY" and summary.human_approval_required and not summary.human_approved:
        status = "APPROVAL_REQUIRED"
    elif (
        dry_run_status == "DRY_RUN_READY"
        and approval_status == "APPROVAL_REQUIRED"
        and summary.human_approval_required
        and summary.human_approved
        and explicit_testnet_review_placeholder_enabled
    ):
        status = "TESTNET_REVIEW_READY"
    else:
        status = "REVIEW_READY"

    return ProofAnchorGovernanceStatusV1(
        status=status,  # type: ignore[arg-type]
        valid=(status in {"APPROVAL_REQUIRED", "REVIEW_READY", "TESTNET_REVIEW_READY"}),
        blocked=(status == "BLOCKED"),
        approval_required=(status == "APPROVAL_REQUIRED"),
        testnet_review_ready=(status == "TESTNET_REVIEW_READY"),
        placeholder_only=(status == "PLACEHOLDER_ONLY"),
        errors=errors,
        warnings=warnings,
    )


def build_proof_anchor_governance_bundle(
    *,
    payload: KeetaSetInfoAnchorPayloadV1,
    submit_plan: KeetaSetInfoSubmitPlanV1,
    readiness_gate: KeetaSetInfoSubmitReadinessGateV1,
    dry_run: KeetaSetInfoSubmitDryRunV1,
    approval_artifact: KeetaSetInfoSubmitApprovalArtifactV1,
    explicit_testnet_review_placeholder_enabled: bool = False,
    generated_at: datetime | None = None,
) -> ProofAnchorGovernanceBundleV1:
    ts = (generated_at or approval_artifact.created_at).astimezone(UTC).replace(microsecond=0)

    payload_validation = validate_keeta_set_info_anchor_payload(payload=payload)
    plan_validation = validate_keeta_set_info_submit_plan(submit_plan=submit_plan)
    readiness_validation = validate_keeta_set_info_submit_readiness_gate(readiness_gate=readiness_gate)
    dry_run_validation = validate_keeta_set_info_submit_dry_run(dry_run=dry_run)
    approval_validation = validate_keeta_set_info_submit_approval_artifact(artifact=approval_artifact)

    summary = ProofAnchorGovernanceSummaryV1(
        payload_hash=submit_plan.source_payload_hash,
        metadata_hash=payload.metadata_hash,
        submit_plan_hash=submit_plan.submit_plan_hash,
        submit_plan_status=submit_plan.status.status,
        readiness_gate_hash=readiness_gate.readiness_gate_hash,
        readiness_status=readiness_gate.status.status,
        dry_run_hash=dry_run.dry_run_hash,
        dry_run_status=dry_run.status.status,
        approval_artifact_hash=approval_artifact.approval_artifact_hash,
        approval_status=approval_artifact.status.status,
        target_network=dry_run.preview.target_network,
        sdk_method_preview=dry_run.preview.sdk_method,
        human_approval_required=approval_artifact.human_approval_required,
        human_approved=approval_artifact.human_approved,
    )
    safety_summary = ProofAnchorGovernanceSafetySummaryV1(
        no_submit_performed=bool(
            approval_artifact.no_submit_performed and dry_run.no_submit_performed and submit_plan.safety_flags.no_submit_performed
        ),
        no_network_call_performed=bool(dry_run.no_network_call_performed),
        no_blockchain_write_performed=bool(dry_run.no_blockchain_write_performed),
        no_private_key_handling=bool(
            dry_run.no_private_key_required and submit_plan.safety_flags.no_private_keys
        ),
        human_approval_required=approval_artifact.human_approval_required,
    )
    errors: list[str] = []
    warnings: list[str] = []
    if not payload_validation.valid:
        errors.append("payload validation failed")
        warnings.extend(payload_validation.errors)
    if not plan_validation.valid:
        errors.append("submit plan validation failed")
        warnings.extend(plan_validation.errors)
    if not readiness_validation.valid:
        warnings.extend(readiness_validation.errors)
    if not dry_run_validation.valid:
        warnings.extend(dry_run_validation.errors)
    if not approval_validation.valid:
        warnings.extend(approval_validation.errors)
    for hash_name, hash_value in (
        ("payload_hash", summary.payload_hash),
        ("metadata_hash", summary.metadata_hash),
        ("submit_plan_hash", summary.submit_plan_hash),
        ("readiness_gate_hash", summary.readiness_gate_hash),
        ("dry_run_hash", summary.dry_run_hash),
        ("approval_artifact_hash", summary.approval_artifact_hash),
    ):
        if not str(hash_value).startswith("sha256:"):
            errors.append(f"{hash_name} must be sha256:*")

    status = _resolve_governance_status(
        summary=summary,
        safety_summary=safety_summary,
        explicit_testnet_review_placeholder_enabled=explicit_testnet_review_placeholder_enabled,
        errors=errors,
        warnings=list(dict.fromkeys(warnings)),
    )
    bundle = ProofAnchorGovernanceBundleV1(
        generated_at=ts,
        summary=summary,
        safety_summary=safety_summary,
        status=status,
        no_submit_confirmation=True,
        governance_bundle_hash="sha256:pending",
    )
    bundle.governance_bundle_hash = _compute_governance_bundle_hash(bundle)
    return bundle


def validate_proof_anchor_governance_bundle(
    *,
    bundle: ProofAnchorGovernanceBundleV1,
) -> ProofAnchorGovernanceStatusV1:
    errors: list[str] = []
    warnings: list[str] = []

    if not bundle.no_submit_confirmation:
        errors.append("no_submit_confirmation must be true")
    if not bundle.safety_summary.no_submit_performed:
        errors.append("safety summary no_submit_performed must be true")
    if not bundle.safety_summary.no_network_call_performed:
        errors.append("safety summary no_network_call_performed must be true")
    if not bundle.safety_summary.no_blockchain_write_performed:
        errors.append("safety summary no_blockchain_write_performed must be true")
    if not bundle.safety_summary.no_private_key_handling:
        errors.append("safety summary no_private_key_handling must be true")
    if not bundle.safety_summary.human_approval_required:
        errors.append("safety summary human_approval_required must be true")

    summary = bundle.summary
    for hash_name, hash_value in (
        ("payload_hash", summary.payload_hash),
        ("metadata_hash", summary.metadata_hash),
        ("submit_plan_hash", summary.submit_plan_hash),
        ("readiness_gate_hash", summary.readiness_gate_hash),
        ("dry_run_hash", summary.dry_run_hash),
        ("approval_artifact_hash", summary.approval_artifact_hash),
    ):
        if not hash_value.startswith("sha256:"):
            errors.append(f"{hash_name} must start with sha256:")

    if "setinfo" not in summary.sdk_method_preview.lower():
        errors.append("sdk_method_preview must contain setInfo")

    expected_hash = _compute_governance_bundle_hash(bundle)
    if bundle.governance_bundle_hash != expected_hash:
        errors.append("governance_bundle_hash mismatch")

    computed = _resolve_governance_status(
        summary=bundle.summary,
        safety_summary=bundle.safety_summary,
        explicit_testnet_review_placeholder_enabled=False,
        errors=errors,
        warnings=warnings,
    )
    if bundle.status.status != computed.status:
        errors.append("status mismatch against deterministic governance classification")

    if errors:
        return ProofAnchorGovernanceStatusV1(
            status="BLOCKED",
            valid=False,
            blocked=True,
            approval_required=False,
            testnet_review_ready=False,
            placeholder_only=False,
            errors=errors,
            warnings=list(dict.fromkeys([*bundle.status.warnings, *warnings])),
        )
    return computed.model_copy(update={"warnings": list(dict.fromkeys([*bundle.status.warnings, *warnings]))})


def build_proof_anchor_governance_manifest(
    *,
    bundle: ProofAnchorGovernanceBundleV1,
    validation: ProofAnchorGovernanceStatusV1,
    bundle_path: Path = DEFAULT_PROOF_ANCHOR_GOVERNANCE_BUNDLE_PATH,
    generated_at: datetime | None = None,
) -> ProofAnchorGovernanceManifestV1:
    ts = (generated_at or bundle.generated_at).astimezone(UTC).replace(microsecond=0)
    bundle_size_bytes = _size_bytes(bundle.model_dump(mode="json"))
    manifest_material = {
        "schema_version": "agent_arena.proof_anchor_governance_manifest.v1",
        "bundle_path": str(bundle_path),
        "governance_bundle_hash": bundle.governance_bundle_hash,
        "bundle_size_bytes": bundle_size_bytes,
        "status": validation.status,
        "valid": validation.valid,
        "payload_hash": bundle.summary.payload_hash,
        "submit_plan_hash": bundle.summary.submit_plan_hash,
        "readiness_gate_hash": bundle.summary.readiness_gate_hash,
        "dry_run_hash": bundle.summary.dry_run_hash,
        "approval_artifact_hash": bundle.summary.approval_artifact_hash,
    }
    return ProofAnchorGovernanceManifestV1(
        generated_at=ts,
        bundle_path=str(bundle_path),
        governance_bundle_hash=bundle.governance_bundle_hash,
        bundle_size_bytes=bundle_size_bytes,
        status=validation.status,
        valid=validation.valid,
        payload_hash=bundle.summary.payload_hash,
        submit_plan_hash=bundle.summary.submit_plan_hash,
        readiness_gate_hash=bundle.summary.readiness_gate_hash,
        dry_run_hash=bundle.summary.dry_run_hash,
        approval_artifact_hash=bundle.summary.approval_artifact_hash,
        manifest_hash=canonical_json_hash(manifest_material),
    )


def export_proof_anchor_governance_bundle(
    *,
    bundle: ProofAnchorGovernanceBundleV1,
    bundle_path: Path = DEFAULT_PROOF_ANCHOR_GOVERNANCE_BUNDLE_PATH,
    manifest_path: Path = DEFAULT_PROOF_ANCHOR_GOVERNANCE_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> ProofAnchorGovernanceBuildResultV1:
    validation = validate_proof_anchor_governance_bundle(bundle=bundle)
    manifest = build_proof_anchor_governance_manifest(
        bundle=bundle,
        validation=validation,
        bundle_path=bundle_path,
        generated_at=generated_at,
    )

    bundle_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    bundle_path.write_text(
        json.dumps(bundle.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return ProofAnchorGovernanceBuildResultV1(
        bundle=bundle,
        validation=validation,
        manifest=manifest,
    )
