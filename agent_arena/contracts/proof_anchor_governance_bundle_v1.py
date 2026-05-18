from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ProofAnchorGovernanceStateV1 = Literal[
    "BLOCKED",
    "REVIEW_READY",
    "APPROVAL_REQUIRED",
    "TESTNET_REVIEW_READY",
    "PLACEHOLDER_ONLY",
]


class ProofAnchorGovernanceSummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_governance_summary.v1"] = (
        "agent_arena.proof_anchor_governance_summary.v1"
    )
    payload_hash: str = Field(min_length=8, max_length=200)
    metadata_hash: str = Field(min_length=8, max_length=200)
    submit_plan_hash: str = Field(min_length=8, max_length=200)
    submit_plan_status: str = Field(min_length=3, max_length=200)
    readiness_gate_hash: str = Field(min_length=8, max_length=200)
    readiness_status: str = Field(min_length=3, max_length=200)
    dry_run_hash: str = Field(min_length=8, max_length=200)
    dry_run_status: str = Field(min_length=3, max_length=200)
    approval_artifact_hash: str = Field(min_length=8, max_length=200)
    approval_status: str = Field(min_length=3, max_length=200)
    target_network: str = Field(min_length=3, max_length=200)
    sdk_method_preview: str = Field(min_length=3, max_length=200)
    human_approval_required: bool
    human_approved: bool


class ProofAnchorGovernanceSafetySummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_governance_safety_summary.v1"] = (
        "agent_arena.proof_anchor_governance_safety_summary.v1"
    )
    no_submit_performed: bool
    no_network_call_performed: bool
    no_blockchain_write_performed: bool
    no_private_key_handling: bool
    human_approval_required: bool


class ProofAnchorGovernanceStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_governance_status.v1"] = (
        "agent_arena.proof_anchor_governance_status.v1"
    )
    status: ProofAnchorGovernanceStateV1
    valid: bool
    blocked: bool
    approval_required: bool
    testnet_review_ready: bool
    placeholder_only: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ProofAnchorGovernanceBundleV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_governance_bundle.v1"] = "agent_arena.proof_anchor_governance_bundle.v1"
    project: Literal["ANVIANTA"] = "ANVIANTA"
    generated_at: datetime
    summary: ProofAnchorGovernanceSummaryV1
    safety_summary: ProofAnchorGovernanceSafetySummaryV1
    status: ProofAnchorGovernanceStatusV1
    no_submit_confirmation: bool = True
    governance_bundle_hash: str = Field(min_length=8, max_length=200)


class ProofAnchorGovernanceManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_governance_manifest.v1"] = (
        "agent_arena.proof_anchor_governance_manifest.v1"
    )
    generated_at: datetime
    bundle_path: str
    governance_bundle_hash: str = Field(min_length=8, max_length=200)
    bundle_size_bytes: int = Field(ge=0)
    status: ProofAnchorGovernanceStateV1
    valid: bool
    payload_hash: str = Field(min_length=8, max_length=200)
    submit_plan_hash: str = Field(min_length=8, max_length=200)
    readiness_gate_hash: str = Field(min_length=8, max_length=200)
    dry_run_hash: str = Field(min_length=8, max_length=200)
    approval_artifact_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class ProofAnchorGovernanceBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.proof_anchor_governance_build_result.v1"] = (
        "agent_arena.proof_anchor_governance_build_result.v1"
    )
    bundle: ProofAnchorGovernanceBundleV1
    validation: ProofAnchorGovernanceStatusV1
    manifest: ProofAnchorGovernanceManifestV1
