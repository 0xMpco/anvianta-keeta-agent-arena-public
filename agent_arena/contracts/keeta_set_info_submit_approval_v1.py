from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


KeetaSetInfoSubmitApprovalStateV1 = Literal[
    "APPROVAL_REQUIRED",
    "APPROVED_PLACEHOLDER_ONLY",
    "BLOCKED",
    "NOT_READY",
]


class KeetaSetInfoSubmitApprovalStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_approval_status.v1"] = (
        "agent_arena.keeta_set_info_submit_approval_status.v1"
    )
    status: KeetaSetInfoSubmitApprovalStateV1
    valid: bool
    blocked: bool
    approval_required: bool
    not_ready: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class KeetaSetInfoSubmitApprovalChecklistV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_approval_checklist.v1"] = (
        "agent_arena.keeta_set_info_submit_approval_checklist.v1"
    )
    payload_valid: bool
    submit_plan_valid: bool
    readiness_gate_valid: bool
    dry_run_valid: bool
    hashes_present: bool
    safety_flags_all_true: bool
    target_network_placeholder_valid: bool
    sdk_method_preview_contains_set_info: bool
    no_submit_performed: bool


class KeetaSetInfoSubmitApprovalArtifactV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_approval_artifact.v1"] = (
        "agent_arena.keeta_set_info_submit_approval_artifact.v1"
    )
    artifact_id: str = Field(min_length=8, max_length=200)
    created_at: datetime
    payload_hash: str = Field(min_length=8, max_length=200)
    metadata_hash: str = Field(min_length=8, max_length=200)
    submit_plan_hash: str = Field(min_length=8, max_length=200)
    readiness_gate_hash: str = Field(min_length=8, max_length=200)
    dry_run_hash: str = Field(min_length=8, max_length=200)
    readiness_status: str = Field(min_length=3, max_length=200)
    dry_run_status: str = Field(min_length=3, max_length=200)
    target_network: str = Field(min_length=3, max_length=200)
    sdk_method_preview: str = Field(min_length=3, max_length=200)
    safety_flags: dict[str, bool] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    checklist: KeetaSetInfoSubmitApprovalChecklistV1
    human_approval_required: bool = True
    human_approved: bool = False
    approval_note_placeholder: str = Field(min_length=3, max_length=1000)
    no_submit_performed: bool = True
    status: KeetaSetInfoSubmitApprovalStatusV1
    approval_artifact_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoSubmitApprovalManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_approval_manifest.v1"] = (
        "agent_arena.keeta_set_info_submit_approval_manifest.v1"
    )
    generated_at: datetime
    artifact_path: str
    approval_artifact_hash: str = Field(min_length=8, max_length=200)
    artifact_size_bytes: int = Field(ge=0)
    status: KeetaSetInfoSubmitApprovalStateV1
    valid: bool
    payload_hash: str = Field(min_length=8, max_length=200)
    submit_plan_hash: str = Field(min_length=8, max_length=200)
    readiness_gate_hash: str = Field(min_length=8, max_length=200)
    dry_run_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoSubmitApprovalBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_approval_build_result.v1"] = (
        "agent_arena.keeta_set_info_submit_approval_build_result.v1"
    )
    artifact: KeetaSetInfoSubmitApprovalArtifactV1
    validation: KeetaSetInfoSubmitApprovalStatusV1
    manifest: KeetaSetInfoSubmitApprovalManifestV1
