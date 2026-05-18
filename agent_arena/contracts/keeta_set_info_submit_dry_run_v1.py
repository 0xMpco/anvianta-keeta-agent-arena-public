from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


KeetaSetInfoSubmitDryRunStateV1 = Literal[
    "DRY_RUN_READY",
    "BLOCKED_BY_READINESS_GATE",
    "INVALID_PAYLOAD",
    "INVALID_PLAN",
    "PLACEHOLDER_ONLY",
]


class KeetaSetInfoSubmitDryRunStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_dry_run_status.v1"] = (
        "agent_arena.keeta_set_info_submit_dry_run_status.v1"
    )
    status: KeetaSetInfoSubmitDryRunStateV1
    valid: bool
    dry_run_ready: bool
    blocked_by_readiness_gate: bool
    allow_future_testnet_submit_review: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class KeetaSetInfoSubmitDryRunPreviewV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_dry_run_preview.v1"] = (
        "agent_arena.keeta_set_info_submit_dry_run_preview.v1"
    )
    sdk_method: Literal["setInfo"] = "setInfo"
    payload_field: str = Field(min_length=3, max_length=200)
    target_network: Literal["KEETA_TESTNET_PLACEHOLDER"] = "KEETA_TESTNET_PLACEHOLDER"
    submit_mode: Literal["FUTURE_GUARDED_TESTNET_SUBMIT"] = "FUTURE_GUARDED_TESTNET_SUBMIT"
    metadata_payload: dict[str, Any] = Field(default_factory=dict)
    readiness_gate_status: str = Field(min_length=3, max_length=200)
    allow_future_testnet_submit_review: bool
    reasons_submit_not_performed: list[str] = Field(default_factory=list)


class KeetaSetInfoSubmitDryRunV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_dry_run.v1"] = "agent_arena.keeta_set_info_submit_dry_run.v1"
    project: Literal["ANVIANTA"] = "ANVIANTA"
    generated_at: datetime
    source_payload_schema_version: str = Field(min_length=3, max_length=200)
    source_submit_plan_schema_version: str = Field(min_length=3, max_length=200)
    source_readiness_gate_schema_version: str = Field(min_length=3, max_length=200)
    source_payload_hash: str = Field(min_length=8, max_length=200)
    source_submit_plan_hash: str = Field(min_length=8, max_length=200)
    source_readiness_gate_hash: str = Field(min_length=8, max_length=200)
    status: KeetaSetInfoSubmitDryRunStatusV1
    preview: KeetaSetInfoSubmitDryRunPreviewV1
    no_submit_performed: bool = True
    no_network_call_performed: bool = True
    no_blockchain_write_performed: bool = True
    no_private_key_required: bool = True
    preview_only: bool = True
    dry_run_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoSubmitDryRunManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_dry_run_manifest.v1"] = (
        "agent_arena.keeta_set_info_submit_dry_run_manifest.v1"
    )
    generated_at: datetime
    dry_run_path: str
    dry_run_hash: str = Field(min_length=8, max_length=200)
    dry_run_size_bytes: int = Field(ge=0)
    status: KeetaSetInfoSubmitDryRunStateV1
    valid: bool
    source_payload_hash: str = Field(min_length=8, max_length=200)
    source_submit_plan_hash: str = Field(min_length=8, max_length=200)
    source_readiness_gate_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoSubmitDryRunBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_dry_run_build_result.v1"] = (
        "agent_arena.keeta_set_info_submit_dry_run_build_result.v1"
    )
    dry_run: KeetaSetInfoSubmitDryRunV1
    validation: KeetaSetInfoSubmitDryRunStatusV1
    manifest: KeetaSetInfoSubmitDryRunManifestV1
