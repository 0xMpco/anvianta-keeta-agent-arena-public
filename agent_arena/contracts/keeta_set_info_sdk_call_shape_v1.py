from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


KeetaSetInfoSdkCallShapeStateV1 = Literal[
    "VERIFIED",
    "PARTIALLY_VERIFIED",
    "NOT_FOUND",
    "AMBIGUOUS",
    "PLACEHOLDER_ONLY",
    "BLOCKED",
]


class KeetaSetInfoSdkCallShapeFindingV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_sdk_call_shape_finding.v1"] = (
        "agent_arena.keeta_set_info_sdk_call_shape_finding.v1"
    )
    finding_id: str = Field(min_length=3, max_length=200)
    severity: Literal["INFO", "WARNING", "ERROR"] = "INFO"
    source: str = Field(min_length=3, max_length=500)
    message: str = Field(min_length=3, max_length=1000)
    details: dict[str, Any] = Field(default_factory=dict)


class KeetaSetInfoSdkCallShapeStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_sdk_call_shape_status.v1"] = (
        "agent_arena.keeta_set_info_sdk_call_shape_status.v1"
    )
    status: KeetaSetInfoSdkCallShapeStateV1
    valid: bool
    method_discoverable: bool
    argument_shape_known: bool
    argument_shape_ambiguous: bool
    ready_for_future_explicit_submit_test: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)


class KeetaSetInfoSdkCallShapeV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_sdk_call_shape.v1"] = "agent_arena.keeta_set_info_sdk_call_shape.v1"
    project: Literal["ANVIANTA"] = "ANVIANTA"
    generated_at: datetime
    method_discoverable: bool
    discoverable_in: list[str] = Field(default_factory=list)
    callable_name: str | None = Field(default=None, max_length=300)
    callable_path: str | None = Field(default=None, max_length=500)
    payload_field: str | None = Field(default=None, max_length=200)
    expected_argument_shape: dict[str, Any] = Field(default_factory=dict)
    method_signature_excerpt: str | None = Field(default=None, max_length=1000)
    future_call_preview_metadata_only: dict[str, Any] = Field(default_factory=dict)
    findings: list[KeetaSetInfoSdkCallShapeFindingV1] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    status: KeetaSetInfoSdkCallShapeStatusV1
    no_submit_performed: bool = True
    no_network_call_performed: bool = True
    no_blockchain_write_performed: bool = True
    no_private_key_handling: bool = True
    call_shape_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoSdkCallShapeManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_sdk_call_shape_manifest.v1"] = (
        "agent_arena.keeta_set_info_sdk_call_shape_manifest.v1"
    )
    generated_at: datetime
    call_shape_path: str
    call_shape_hash: str = Field(min_length=8, max_length=200)
    call_shape_size_bytes: int = Field(ge=0)
    status: KeetaSetInfoSdkCallShapeStateV1
    method_discoverable: bool
    ready_for_future_explicit_submit_test: bool
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoSdkCallShapeBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_sdk_call_shape_build_result.v1"] = (
        "agent_arena.keeta_set_info_sdk_call_shape_build_result.v1"
    )
    call_shape: KeetaSetInfoSdkCallShapeV1
    validation: KeetaSetInfoSdkCallShapeStatusV1
    manifest: KeetaSetInfoSdkCallShapeManifestV1
