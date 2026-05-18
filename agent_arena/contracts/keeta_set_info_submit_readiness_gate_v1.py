from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


KeetaSetInfoSubmitReadinessStateV1 = Literal[
    "BLOCKED",
    "REVIEW_REQUIRED",
    "REVIEW_READY",
    "TESTNET_READY",
    "INVALID_CONFIGURATION",
    "PLACEHOLDER_ONLY",
]


class KeetaSetInfoSubmitReadinessCheckV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_readiness_check.v1"] = (
        "agent_arena.keeta_set_info_submit_readiness_check.v1"
    )
    check_id: str = Field(min_length=3, max_length=200)
    passed: bool
    severity: Literal["ERROR", "WARNING", "INFO"] = "ERROR"
    message: str = Field(min_length=3, max_length=500)
    details: dict[str, Any] = Field(default_factory=dict)


class KeetaSetInfoSubmitReadinessStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_readiness_status.v1"] = (
        "agent_arena.keeta_set_info_submit_readiness_status.v1"
    )
    status: KeetaSetInfoSubmitReadinessStateV1
    valid: bool
    blocked: bool
    review_required: bool
    review_ready: bool
    testnet_ready: bool
    placeholder_only: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class KeetaSetInfoSubmitReadinessGateV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_readiness_gate.v1"] = (
        "agent_arena.keeta_set_info_submit_readiness_gate.v1"
    )
    project: Literal["ANVIANTA"] = "ANVIANTA"
    generated_at: datetime
    source_payload_schema_version: str = Field(min_length=3, max_length=200)
    source_submit_plan_schema_version: str = Field(min_length=3, max_length=200)
    source_payload_hash: str = Field(min_length=8, max_length=200)
    source_submit_plan_hash: str = Field(min_length=8, max_length=200)
    metadata_hash: str = Field(min_length=8, max_length=200)
    payload_size_bytes: int = Field(ge=0)
    max_payload_size_bytes: int = Field(ge=1)
    future_testnet_placeholder_enabled: bool = False
    checks: list[KeetaSetInfoSubmitReadinessCheckV1] = Field(default_factory=list)
    status: KeetaSetInfoSubmitReadinessStatusV1
    readiness_gate_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoSubmitReadinessManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_readiness_manifest.v1"] = (
        "agent_arena.keeta_set_info_submit_readiness_manifest.v1"
    )
    generated_at: datetime
    readiness_gate_path: str
    readiness_gate_hash: str = Field(min_length=8, max_length=200)
    readiness_gate_size_bytes: int = Field(ge=0)
    status: KeetaSetInfoSubmitReadinessStateV1
    valid: bool
    source_payload_hash: str = Field(min_length=8, max_length=200)
    source_submit_plan_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoSubmitReadinessBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_submit_readiness_build_result.v1"] = (
        "agent_arena.keeta_set_info_submit_readiness_build_result.v1"
    )
    readiness_gate: KeetaSetInfoSubmitReadinessGateV1
    validation: KeetaSetInfoSubmitReadinessStatusV1
    manifest: KeetaSetInfoSubmitReadinessManifestV1
