from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


KeetaTestnetSubmitPayloadWiringStateV1 = Literal[
    "WIRED_DRY_RUN_READY",
    "BLOCKED_NO_VALID_FIXTURE",
    "BLOCKED_UNSAFE_FIXTURE",
    "PLACEHOLDER_ONLY",
]


class KeetaTestnetSubmitPayloadWiringStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_payload_wiring_status.v1"] = (
        "agent_arena.keeta_testnet_submit_payload_wiring_status.v1"
    )
    status: KeetaTestnetSubmitPayloadWiringStateV1
    valid: bool
    selected_candidate_type: str | None = Field(default=None, max_length=200)
    selected_candidate_id: str | None = Field(default=None, max_length=200)
    fixture_typecheck_performed: bool
    fixture_safe: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)


class KeetaTestnetSubmitPayloadWiringV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_payload_wiring.v1"] = (
        "agent_arena.keeta_testnet_submit_payload_wiring.v1"
    )
    project: Literal["ANVIANTA"] = "ANVIANTA"
    generated_at: datetime
    source_payload_schema_version: str = Field(min_length=3, max_length=200)
    source_payload_hash: str = Field(min_length=8, max_length=200)
    source_metadata_hash: str = Field(min_length=8, max_length=200)
    source_fixture_status: str = Field(min_length=3, max_length=200)
    source_fixture_hash: str = Field(min_length=8, max_length=200)
    source_call_shape_hash: str = Field(min_length=8, max_length=200)
    method: Literal["UserClient.setInfo"] = "UserClient.setInfo"
    info_arg: dict[str, Any] = Field(default_factory=dict)
    options_arg: dict[str, Any] | None = None
    selected_candidate_type: Literal["METADATA_STRING", "MINIMAL_REQUIRED_FIELDS"] | None = None
    selected_candidate_id: str | None = Field(default=None, max_length=200)
    rejected_candidate_types: list[str] = Field(default_factory=list)
    submit_argument_preview: dict[str, Any] = Field(default_factory=dict)
    status: KeetaTestnetSubmitPayloadWiringStatusV1
    no_submit_performed: bool = True
    no_network_call_performed: bool = True
    no_blockchain_write_performed: bool = True
    no_private_key_handling: bool = True
    wiring_hash: str = Field(min_length=8, max_length=200)


class KeetaTestnetSubmitPayloadWiringManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_payload_wiring_manifest.v1"] = (
        "agent_arena.keeta_testnet_submit_payload_wiring_manifest.v1"
    )
    generated_at: datetime
    wiring_path: str
    wiring_hash: str = Field(min_length=8, max_length=200)
    wiring_size_bytes: int = Field(ge=0)
    status: KeetaTestnetSubmitPayloadWiringStateV1
    selected_candidate_type: str | None = Field(default=None, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaTestnetSubmitPayloadWiringBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_payload_wiring_build_result.v1"] = (
        "agent_arena.keeta_testnet_submit_payload_wiring_build_result.v1"
    )
    wiring: KeetaTestnetSubmitPayloadWiringV1
    validation: KeetaTestnetSubmitPayloadWiringStatusV1
    manifest: KeetaTestnetSubmitPayloadWiringManifestV1
