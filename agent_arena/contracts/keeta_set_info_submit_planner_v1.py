from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.keeta_set_info_anchor_v1 import KeetaSetInfoAnchorValidationResultV1


KeetaSetInfoSubmitPlanStateV1 = Literal[
    "INVALID_PAYLOAD",
    "DRY_RUN_READY",
    "READY_FOR_TESTNET_REVIEW",
    "BLOCKED_BY_SAFETY_RULE",
    "PLACEHOLDER_ONLY",
]


class KeetaSetInfoSubmitTargetV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_target.v1"] = "agent_arena.keeta_set_info_submit_target.v1"
    network: Literal["KEETA_TESTNET_PLACEHOLDER"] = "KEETA_TESTNET_PLACEHOLDER"
    environment: Literal["testnet_review_placeholder"] = "testnet_review_placeholder"
    chain_id_placeholder: str = Field(default="KEETA_CHAIN_ID_PLACEHOLDER", min_length=3, max_length=200)


class KeetaSetInfoSubmitSafetyFlagsV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_safety_flags.v1"] = (
        "agent_arena.keeta_set_info_submit_safety_flags.v1"
    )
    no_submit_performed: bool = True
    local_only: bool = True
    no_private_keys: bool = True
    dry_run_only: bool = True
    no_blockchain_write_performed: bool = True


class KeetaSetInfoSubmitPreviewV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_preview.v1"] = "agent_arena.keeta_set_info_submit_preview.v1"
    would_submit_payload: dict[str, Any] = Field(default_factory=dict)
    estimated_payload_size_bytes: int = Field(ge=0)
    future_sdk_method: str = Field(min_length=3, max_length=200)
    future_submit_mode: str = Field(min_length=3, max_length=200)
    future_wallet_source: str = Field(min_length=3, max_length=200)
    warnings: list[str] = Field(default_factory=list)


class KeetaSetInfoSubmitPlanStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_plan_status.v1"] = "agent_arena.keeta_set_info_submit_plan_status.v1"
    status: KeetaSetInfoSubmitPlanStateV1
    valid: bool
    dry_run_ready: bool
    ready_for_testnet_review: bool
    estimated_submit_readiness: Literal["NOT_READY", "DRY_RUN_READY", "READY_FOR_TESTNET_REVIEW", "PLACEHOLDER_ONLY"]
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class KeetaSetInfoSubmitPlanV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_plan.v1"] = "agent_arena.keeta_set_info_submit_plan.v1"
    project: Literal["ANVIANTA"] = "ANVIANTA"
    created_at: datetime
    source_payload_schema_version: str = Field(min_length=3, max_length=200)
    source_payload_hash: str = Field(min_length=8, max_length=200)
    source_metadata_hash: str = Field(min_length=8, max_length=200)
    source_payload_size_bytes: int = Field(ge=0)
    payload_validation: KeetaSetInfoAnchorValidationResultV1
    status: KeetaSetInfoSubmitPlanStatusV1
    target: KeetaSetInfoSubmitTargetV1
    safety_flags: KeetaSetInfoSubmitSafetyFlagsV1
    preview: KeetaSetInfoSubmitPreviewV1
    submit_plan_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoSubmitPlanManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_plan_manifest.v1"] = (
        "agent_arena.keeta_set_info_submit_plan_manifest.v1"
    )
    generated_at: datetime
    submit_plan_path: str
    submit_plan_hash: str = Field(min_length=8, max_length=200)
    submit_plan_size_bytes: int = Field(ge=0)
    status: KeetaSetInfoSubmitPlanStateV1
    dry_run_ready: bool
    target_network: str = Field(min_length=3, max_length=200)
    source_payload_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoSubmitPlannerBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_planner_build_result.v1"] = (
        "agent_arena.keeta_set_info_submit_planner_build_result.v1"
    )
    submit_plan: KeetaSetInfoSubmitPlanV1
    validation: KeetaSetInfoSubmitPlanStatusV1
    manifest: KeetaSetInfoSubmitPlanManifestV1
