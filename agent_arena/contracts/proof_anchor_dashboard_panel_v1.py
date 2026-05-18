from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.proof_anchor_governance_bundle_v1 import ProofAnchorGovernanceStateV1


ProofAnchorDashboardUiStatusV1 = Literal[
    "BLOCKED",
    "NEEDS_HUMAN_REVIEW",
    "READY_FOR_TESTNET_REVIEW",
    "PLACEHOLDER_ONLY",
    "SAFE_LOCAL_ONLY",
]


class ProofAnchorDashboardStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_dashboard_status.v1"] = (
        "agent_arena.proof_anchor_dashboard_status.v1"
    )
    governance_status: ProofAnchorGovernanceStateV1
    ui_status: ProofAnchorDashboardUiStatusV1
    valid: bool
    blocked: bool
    needs_human_review: bool
    ready_for_testnet_review: bool
    placeholder_only: bool
    safe_local_only: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ProofAnchorDashboardChecklistRowV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_dashboard_checklist_row.v1"] = (
        "agent_arena.proof_anchor_dashboard_checklist_row.v1"
    )
    row_id: str = Field(min_length=3, max_length=120)
    label: str = Field(min_length=3, max_length=240)
    passed: bool
    severity: Literal["ERROR", "WARNING", "INFO"] = "ERROR"
    message: str = Field(min_length=3, max_length=600)
    details: dict[str, Any] = Field(default_factory=dict)


class ProofAnchorDashboardSafetyRowV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_dashboard_safety_row.v1"] = (
        "agent_arena.proof_anchor_dashboard_safety_row.v1"
    )
    flag_key: str = Field(min_length=3, max_length=120)
    label: str = Field(min_length=3, max_length=240)
    value: bool
    expected_true: bool = True
    details: str = Field(min_length=3, max_length=600)


class ProofAnchorDashboardNextActionV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_dashboard_next_action.v1"] = (
        "agent_arena.proof_anchor_dashboard_next_action.v1"
    )
    action_key: str = Field(min_length=3, max_length=120)
    title: str = Field(min_length=3, max_length=240)
    description: str = Field(min_length=3, max_length=1200)


class ProofAnchorDashboardPanelV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_dashboard_panel.v1"] = "agent_arena.proof_anchor_dashboard_panel.v1"
    project: Literal["ANVIANTA"] = "ANVIANTA"
    generated_at: datetime
    status: ProofAnchorDashboardStatusV1
    governance_bundle_hash: str = Field(min_length=8, max_length=200)
    anchor_payload_hash: str = Field(min_length=8, max_length=200)
    metadata_hash: str = Field(min_length=8, max_length=200)
    submit_plan_hash: str = Field(min_length=8, max_length=200)
    readiness_status: str = Field(min_length=3, max_length=200)
    dry_run_status: str = Field(min_length=3, max_length=200)
    approval_status: str = Field(min_length=3, max_length=200)
    human_approval_required: bool
    human_approved: bool
    safety_flags_summary: list[ProofAnchorDashboardSafetyRowV1] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    checklist_rows: list[ProofAnchorDashboardChecklistRowV1] = Field(default_factory=list)
    next_recommended_action: ProofAnchorDashboardNextActionV1
    no_submit_confirmation: bool = True
    artifact_paths: dict[str, str] = Field(default_factory=dict)
    panel_hash: str = Field(min_length=8, max_length=200)


class ProofAnchorDashboardManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_dashboard_panel_manifest.v1"] = (
        "agent_arena.proof_anchor_dashboard_panel_manifest.v1"
    )
    generated_at: datetime
    panel_path: str
    panel_hash: str = Field(min_length=8, max_length=200)
    panel_size_bytes: int = Field(ge=0)
    ui_status: ProofAnchorDashboardUiStatusV1
    governance_status: ProofAnchorGovernanceStateV1
    governance_bundle_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class ProofAnchorDashboardBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_dashboard_build_result.v1"] = (
        "agent_arena.proof_anchor_dashboard_build_result.v1"
    )
    panel: ProofAnchorDashboardPanelV1
    validation: ProofAnchorDashboardStatusV1
    manifest: ProofAnchorDashboardManifestV1
