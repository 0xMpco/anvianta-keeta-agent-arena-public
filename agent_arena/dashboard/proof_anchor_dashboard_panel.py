from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.proof_anchor_dashboard_panel_v1 import (
    ProofAnchorDashboardBuildResultV1,
    ProofAnchorDashboardChecklistRowV1,
    ProofAnchorDashboardManifestV1,
    ProofAnchorDashboardNextActionV1,
    ProofAnchorDashboardPanelV1,
    ProofAnchorDashboardSafetyRowV1,
    ProofAnchorDashboardStatusV1,
    ProofAnchorDashboardUiStatusV1,
)
from agent_arena.contracts.proof_anchor_governance_bundle_v1 import ProofAnchorGovernanceBundleV1
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.keeta_set_info_anchor import (
    DEFAULT_KEETA_SET_INFO_ANCHOR_MANIFEST_PATH,
    DEFAULT_KEETA_SET_INFO_ANCHOR_PAYLOAD_PATH,
)
from agent_arena.proof.keeta_set_info_submit_approval import (
    DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_ARTIFACT_PATH,
    DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_MANIFEST_PATH,
)
from agent_arena.proof.keeta_set_info_submit_dry_run import (
    DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_MANIFEST_PATH,
    DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_PATH,
)
from agent_arena.proof.keeta_set_info_submit_planner import (
    DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_MANIFEST_PATH,
    DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_PATH,
)
from agent_arena.proof.keeta_set_info_submit_readiness_gate import (
    DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_GATE_PATH,
    DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_MANIFEST_PATH,
)
from agent_arena.proof.proof_anchor_governance_bundle import (
    DEFAULT_PROOF_ANCHOR_GOVERNANCE_BUNDLE_PATH,
    DEFAULT_PROOF_ANCHOR_GOVERNANCE_MANIFEST_PATH,
)


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_PATH = (
    ROOT / "artifacts" / "proof_anchor_dashboard_panel" / "proof_anchor_dashboard_panel.json"
)
DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH = (
    ROOT / "artifacts" / "proof_anchor_dashboard_panel" / "proof_anchor_dashboard_panel_manifest.json"
)


def _canonical_json_text(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _size_bytes(obj: Any) -> int:
    return len(_canonical_json_text(obj).encode("utf-8"))


def _compute_panel_hash(panel: ProofAnchorDashboardPanelV1) -> str:
    material = panel.model_dump(mode="json")
    material["panel_hash"] = None
    return canonical_json_hash(material)


def _map_ui_status(governance_status: str) -> ProofAnchorDashboardUiStatusV1:
    mapping: dict[str, ProofAnchorDashboardUiStatusV1] = {
        "BLOCKED": "BLOCKED",
        "APPROVAL_REQUIRED": "NEEDS_HUMAN_REVIEW",
        "TESTNET_REVIEW_READY": "READY_FOR_TESTNET_REVIEW",
        "PLACEHOLDER_ONLY": "PLACEHOLDER_ONLY",
        "REVIEW_READY": "SAFE_LOCAL_ONLY",
    }
    return mapping.get(governance_status, "BLOCKED")


def _build_next_action(ui_status: ProofAnchorDashboardUiStatusV1) -> ProofAnchorDashboardNextActionV1:
    if ui_status == "BLOCKED":
        return ProofAnchorDashboardNextActionV1(
            action_key="inspect_failed_checks",
            title="Inspect failed checks",
            description="Review checklist errors and governance warnings before any further proof-anchor review steps.",
        )
    if ui_status == "NEEDS_HUMAN_REVIEW":
        return ProofAnchorDashboardNextActionV1(
            action_key="review_approval_artifact",
            title="Review approval artifact",
            description="Review the human approval artifact and checklist evidence in local read-only mode.",
        )
    if ui_status == "READY_FOR_TESTNET_REVIEW":
        return ProofAnchorDashboardNextActionV1(
            action_key="prepare_guarded_submit_plan",
            title="Prepare guarded submit plan",
            description="Prepare future guarded testnet submit separately; this dashboard panel remains read-only and non-submitting.",
        )
    if ui_status == "PLACEHOLDER_ONLY":
        return ProofAnchorDashboardNextActionV1(
            action_key="resolve_placeholders",
            title="Resolve placeholder fields",
            description="Resolve placeholder SDK and network fields before advancing beyond local-only governance review.",
        )
    return ProofAnchorDashboardNextActionV1(
        action_key="keep_local_review_mode",
        title="Keep local proof review mode",
        description="Continue local proof review only; do not enable submit paths in this panel flow.",
    )


def _default_artifact_paths() -> dict[str, str]:
    return {
        "keeta_set_info_anchor_payload_path": str(DEFAULT_KEETA_SET_INFO_ANCHOR_PAYLOAD_PATH),
        "keeta_set_info_anchor_manifest_path": str(DEFAULT_KEETA_SET_INFO_ANCHOR_MANIFEST_PATH),
        "keeta_set_info_submit_plan_path": str(DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_PATH),
        "keeta_set_info_submit_plan_manifest_path": str(DEFAULT_KEETA_SET_INFO_SUBMIT_PLAN_MANIFEST_PATH),
        "keeta_set_info_submit_readiness_gate_path": str(DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_GATE_PATH),
        "keeta_set_info_submit_readiness_manifest_path": str(DEFAULT_KEETA_SET_INFO_SUBMIT_READINESS_MANIFEST_PATH),
        "keeta_set_info_submit_dry_run_path": str(DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_PATH),
        "keeta_set_info_submit_dry_run_manifest_path": str(DEFAULT_KEETA_SET_INFO_SUBMIT_DRY_RUN_MANIFEST_PATH),
        "keeta_set_info_submit_approval_artifact_path": str(DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_ARTIFACT_PATH),
        "keeta_set_info_submit_approval_manifest_path": str(DEFAULT_KEETA_SET_INFO_SUBMIT_APPROVAL_MANIFEST_PATH),
        "proof_anchor_governance_bundle_path": str(DEFAULT_PROOF_ANCHOR_GOVERNANCE_BUNDLE_PATH),
        "proof_anchor_governance_manifest_path": str(DEFAULT_PROOF_ANCHOR_GOVERNANCE_MANIFEST_PATH),
        "proof_anchor_dashboard_panel_path": str(DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_PATH),
        "proof_anchor_dashboard_panel_manifest_path": str(DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH),
    }


def _build_safety_rows(bundle: ProofAnchorGovernanceBundleV1) -> list[ProofAnchorDashboardSafetyRowV1]:
    safety = bundle.safety_summary
    return [
        ProofAnchorDashboardSafetyRowV1(
            flag_key="no_submit_performed",
            label="No submit performed",
            value=bool(safety.no_submit_performed),
            details="Confirms this flow remains non-submitting and read-only.",
        ),
        ProofAnchorDashboardSafetyRowV1(
            flag_key="no_network_call_performed",
            label="No network call performed",
            value=bool(safety.no_network_call_performed),
            details="Confirms no external network side effects were executed.",
        ),
        ProofAnchorDashboardSafetyRowV1(
            flag_key="no_blockchain_write_performed",
            label="No blockchain write performed",
            value=bool(safety.no_blockchain_write_performed),
            details="Confirms no blockchain mutation happened in this panel pipeline.",
        ),
        ProofAnchorDashboardSafetyRowV1(
            flag_key="no_private_key_handling",
            label="No private key handling",
            value=bool(safety.no_private_key_handling),
            details="Confirms no private key material is required or processed.",
        ),
        ProofAnchorDashboardSafetyRowV1(
            flag_key="human_approval_required",
            label="Human approval required",
            value=bool(safety.human_approval_required),
            details="Confirms the governance flow requires explicit human approval.",
        ),
    ]


def _build_checklist_rows(bundle: ProofAnchorGovernanceBundleV1) -> list[ProofAnchorDashboardChecklistRowV1]:
    summary = bundle.summary
    status = bundle.status
    rows: list[ProofAnchorDashboardChecklistRowV1] = [
        ProofAnchorDashboardChecklistRowV1(
            row_id="anchor_payload_hash_present",
            label="Anchor payload hash present",
            passed=summary.payload_hash.startswith("sha256:"),
            severity="ERROR",
            message=(
                "Anchor payload hash is canonical sha256."
                if summary.payload_hash.startswith("sha256:")
                else "Anchor payload hash is missing or invalid."
            ),
            details={"anchor_payload_hash": summary.payload_hash},
        ),
        ProofAnchorDashboardChecklistRowV1(
            row_id="metadata_hash_present",
            label="Metadata hash present",
            passed=summary.metadata_hash.startswith("sha256:"),
            severity="ERROR",
            message=(
                "Metadata hash is canonical sha256."
                if summary.metadata_hash.startswith("sha256:")
                else "Metadata hash is missing or invalid."
            ),
            details={"metadata_hash": summary.metadata_hash},
        ),
        ProofAnchorDashboardChecklistRowV1(
            row_id="submit_plan_hash_present",
            label="Submit plan hash present",
            passed=summary.submit_plan_hash.startswith("sha256:"),
            severity="ERROR",
            message=(
                "Submit plan hash is canonical sha256."
                if summary.submit_plan_hash.startswith("sha256:")
                else "Submit plan hash is missing or invalid."
            ),
            details={"submit_plan_hash": summary.submit_plan_hash},
        ),
        ProofAnchorDashboardChecklistRowV1(
            row_id="readiness_gate_not_blocked",
            label="Readiness gate not blocked",
            passed=summary.readiness_status not in {"BLOCKED", "INVALID_CONFIGURATION"},
            severity="ERROR",
            message=(
                f"Readiness status is {summary.readiness_status}."
                if summary.readiness_status not in {"BLOCKED", "INVALID_CONFIGURATION"}
                else "Readiness gate is blocked."
            ),
            details={"readiness_status": summary.readiness_status},
        ),
        ProofAnchorDashboardChecklistRowV1(
            row_id="dry_run_not_blocked",
            label="Dry-run not blocked by readiness gate",
            passed=summary.dry_run_status != "BLOCKED_BY_READINESS_GATE",
            severity="ERROR",
            message=(
                f"Dry-run status is {summary.dry_run_status}."
                if summary.dry_run_status != "BLOCKED_BY_READINESS_GATE"
                else "Dry-run is blocked by readiness gate."
            ),
            details={"dry_run_status": summary.dry_run_status},
        ),
        ProofAnchorDashboardChecklistRowV1(
            row_id="approval_required_flag_present",
            label="Approval-required flag present",
            passed=summary.human_approval_required,
            severity="WARNING",
            message=(
                "Human approval requirement is enabled."
                if summary.human_approval_required
                else "Human approval requirement is disabled unexpectedly."
            ),
            details={"human_approval_required": summary.human_approval_required},
        ),
        ProofAnchorDashboardChecklistRowV1(
            row_id="no_submit_confirmation",
            label="No-submit confirmation",
            passed=bundle.no_submit_confirmation,
            severity="ERROR",
            message=(
                "No-submit confirmation is true."
                if bundle.no_submit_confirmation
                else "No-submit confirmation is false."
            ),
            details={"no_submit_confirmation": bundle.no_submit_confirmation},
        ),
        ProofAnchorDashboardChecklistRowV1(
            row_id="governance_valid",
            label="Governance validation state",
            passed=status.valid,
            severity="WARNING",
            message=f"Governance validation status is {status.status}.",
            details={"governance_status": status.status, "governance_valid": status.valid},
        ),
    ]
    return rows


def build_proof_anchor_dashboard_panel(
    *,
    governance_bundle: ProofAnchorGovernanceBundleV1,
    generated_at: datetime | None = None,
    artifact_paths: dict[str, str] | None = None,
) -> ProofAnchorDashboardPanelV1:
    ts = (generated_at or governance_bundle.generated_at).astimezone(UTC).replace(microsecond=0)
    summary = governance_bundle.summary
    governance_status = governance_bundle.status.status
    ui_status = _map_ui_status(governance_status)

    warnings = list(dict.fromkeys([*governance_bundle.status.warnings, *governance_bundle.status.errors]))
    errors = list(governance_bundle.status.errors)

    status = ProofAnchorDashboardStatusV1(
        governance_status=governance_status,
        ui_status=ui_status,
        valid=(ui_status in {"NEEDS_HUMAN_REVIEW", "READY_FOR_TESTNET_REVIEW", "SAFE_LOCAL_ONLY"}),
        blocked=(ui_status == "BLOCKED"),
        needs_human_review=(ui_status == "NEEDS_HUMAN_REVIEW"),
        ready_for_testnet_review=(ui_status == "READY_FOR_TESTNET_REVIEW"),
        placeholder_only=(ui_status == "PLACEHOLDER_ONLY"),
        safe_local_only=(ui_status == "SAFE_LOCAL_ONLY"),
        errors=errors,
        warnings=warnings,
    )

    panel = ProofAnchorDashboardPanelV1(
        generated_at=ts,
        status=status,
        governance_bundle_hash=governance_bundle.governance_bundle_hash,
        anchor_payload_hash=summary.payload_hash,
        metadata_hash=summary.metadata_hash,
        submit_plan_hash=summary.submit_plan_hash,
        readiness_status=summary.readiness_status,
        dry_run_status=summary.dry_run_status,
        approval_status=summary.approval_status,
        human_approval_required=summary.human_approval_required,
        human_approved=summary.human_approved,
        safety_flags_summary=_build_safety_rows(governance_bundle),
        warnings=warnings,
        checklist_rows=_build_checklist_rows(governance_bundle),
        next_recommended_action=_build_next_action(ui_status),
        no_submit_confirmation=governance_bundle.no_submit_confirmation,
        artifact_paths=artifact_paths or _default_artifact_paths(),
        panel_hash="sha256:pending",
    )
    panel.panel_hash = _compute_panel_hash(panel)
    return panel


def validate_proof_anchor_dashboard_panel(*, panel: ProofAnchorDashboardPanelV1) -> ProofAnchorDashboardStatusV1:
    errors: list[str] = []
    warnings: list[str] = []

    expected_ui_status = _map_ui_status(panel.status.governance_status)
    if panel.status.ui_status != expected_ui_status:
        errors.append("ui_status does not match governance status mapping")

    if not panel.no_submit_confirmation:
        errors.append("no_submit_confirmation must be true")

    for hash_name, hash_value in (
        ("governance_bundle_hash", panel.governance_bundle_hash),
        ("anchor_payload_hash", panel.anchor_payload_hash),
        ("metadata_hash", panel.metadata_hash),
        ("submit_plan_hash", panel.submit_plan_hash),
        ("panel_hash", panel.panel_hash),
    ):
        if not str(hash_value).startswith("sha256:"):
            errors.append(f"{hash_name} must start with sha256:")

    safety_flags_by_key = {row.flag_key: row for row in panel.safety_flags_summary}
    required_safety_keys = {
        "no_submit_performed",
        "no_network_call_performed",
        "no_blockchain_write_performed",
        "no_private_key_handling",
        "human_approval_required",
    }
    missing = sorted(required_safety_keys - set(safety_flags_by_key.keys()))
    if missing:
        errors.append(f"missing safety flag rows: {','.join(missing)}")

    for key in required_safety_keys:
        row = safety_flags_by_key.get(key)
        if row is None:
            continue
        if row.expected_true and not row.value:
            errors.append(f"safety flag {key} must be true")

    if not panel.checklist_rows:
        warnings.append("checklist_rows is empty")

    expected_hash = _compute_panel_hash(panel)
    if panel.panel_hash != expected_hash:
        errors.append("panel_hash mismatch")

    computed = panel.status.model_copy(
        update={
            "ui_status": expected_ui_status,
            "valid": (expected_ui_status in {"NEEDS_HUMAN_REVIEW", "READY_FOR_TESTNET_REVIEW", "SAFE_LOCAL_ONLY"}),
            "blocked": (expected_ui_status == "BLOCKED"),
            "needs_human_review": (expected_ui_status == "NEEDS_HUMAN_REVIEW"),
            "ready_for_testnet_review": (expected_ui_status == "READY_FOR_TESTNET_REVIEW"),
            "placeholder_only": (expected_ui_status == "PLACEHOLDER_ONLY"),
            "safe_local_only": (expected_ui_status == "SAFE_LOCAL_ONLY"),
            "errors": list(dict.fromkeys(errors)),
            "warnings": list(dict.fromkeys([*panel.status.warnings, *warnings])),
        }
    )
    if errors:
        return computed.model_copy(
            update={
                "ui_status": "BLOCKED",
                "valid": False,
                "blocked": True,
                "needs_human_review": False,
                "ready_for_testnet_review": False,
                "placeholder_only": False,
                "safe_local_only": False,
            }
        )
    return computed


def build_proof_anchor_dashboard_manifest(
    *,
    panel: ProofAnchorDashboardPanelV1,
    validation: ProofAnchorDashboardStatusV1,
    panel_path: Path = DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_PATH,
    generated_at: datetime | None = None,
) -> ProofAnchorDashboardManifestV1:
    ts = (generated_at or panel.generated_at).astimezone(UTC).replace(microsecond=0)
    panel_size_bytes = _size_bytes(panel.model_dump(mode="json"))
    material = {
        "schema_version": "agent_arena.proof_anchor_dashboard_panel_manifest.v1",
        "panel_path": str(panel_path),
        "panel_hash": panel.panel_hash,
        "panel_size_bytes": panel_size_bytes,
        "ui_status": validation.ui_status,
        "governance_status": validation.governance_status,
        "governance_bundle_hash": panel.governance_bundle_hash,
    }
    return ProofAnchorDashboardManifestV1(
        generated_at=ts,
        panel_path=str(panel_path),
        panel_hash=panel.panel_hash,
        panel_size_bytes=panel_size_bytes,
        ui_status=validation.ui_status,
        governance_status=validation.governance_status,
        governance_bundle_hash=panel.governance_bundle_hash,
        manifest_hash=canonical_json_hash(material),
    )


def export_proof_anchor_dashboard_panel(
    *,
    panel: ProofAnchorDashboardPanelV1,
    panel_path: Path = DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_PATH,
    manifest_path: Path = DEFAULT_PROOF_ANCHOR_DASHBOARD_PANEL_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> ProofAnchorDashboardBuildResultV1:
    validation = validate_proof_anchor_dashboard_panel(panel=panel)
    manifest = build_proof_anchor_dashboard_manifest(
        panel=panel,
        validation=validation,
        panel_path=panel_path,
        generated_at=generated_at,
    )

    panel_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    panel_path.write_text(
        json.dumps(panel.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return ProofAnchorDashboardBuildResultV1(
        panel=panel,
        validation=validation,
        manifest=manifest,
    )
