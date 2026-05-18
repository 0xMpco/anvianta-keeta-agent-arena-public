from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


KeetaSetInfoAccountInfoFixtureStateV1 = Literal[
    "FIXTURE_READY",
    "PARTIALLY_READY",
    "BLOCKED_BY_UNKNOWN_SHAPE",
    "INVALID_CANDIDATE",
    "PLACEHOLDER_ONLY",
]

KeetaSetInfoAccountInfoCandidateTypeV1 = Literal[
    "METADATA_STRING",
    "METADATA_OBJECT",
    "MINIMAL_REQUIRED_FIELDS",
]


class KeetaSetInfoAccountInfoValidationFindingV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_account_info_validation_finding.v1"] = (
        "agent_arena.keeta_set_info_account_info_validation_finding.v1"
    )
    finding_id: str = Field(min_length=3, max_length=200)
    severity: Literal["INFO", "WARNING", "ERROR"] = "INFO"
    message: str = Field(min_length=3, max_length=1000)
    details: dict[str, Any] = Field(default_factory=dict)


class KeetaSetInfoAccountInfoCandidateV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_account_info_candidate.v1"] = (
        "agent_arena.keeta_set_info_account_info_candidate.v1"
    )
    candidate_id: str = Field(min_length=3, max_length=200)
    candidate_type: KeetaSetInfoAccountInfoCandidateTypeV1
    info_payload: dict[str, Any] = Field(default_factory=dict)
    metadata_encoding: Literal["STRING_CANONICAL_JSON", "OBJECT_JSON", "STRING_HASH_ONLY"]
    local_validation_passed: bool
    typescript_compile_evidence: bool = False
    findings: list[KeetaSetInfoAccountInfoValidationFindingV1] = Field(default_factory=list)


class KeetaSetInfoAccountInfoFixtureStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_account_info_fixture_status.v1"] = (
        "agent_arena.keeta_set_info_account_info_fixture_status.v1"
    )
    status: KeetaSetInfoAccountInfoFixtureStateV1
    valid: bool
    metadata_string_candidate_present: bool
    metadata_string_candidate_valid: bool
    object_candidate_present: bool
    object_candidate_valid: bool
    local_typescript_typecheck_performed: bool
    ready_for_future_explicit_submit_test: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)


class KeetaSetInfoAccountInfoFixtureV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_account_info_fixture.v1"] = (
        "agent_arena.keeta_set_info_account_info_fixture.v1"
    )
    project: Literal["ANVIANTA"] = "ANVIANTA"
    generated_at: datetime
    source_payload_schema_version: str = Field(min_length=3, max_length=200)
    source_payload_hash: str = Field(min_length=8, max_length=200)
    source_metadata_hash: str = Field(min_length=8, max_length=200)
    call_shape_status: str = Field(min_length=3, max_length=200)
    call_shape_hash: str = Field(min_length=8, max_length=200)
    metadata_must_be_string_by_local_evidence: bool
    candidates: list[KeetaSetInfoAccountInfoCandidateV1] = Field(default_factory=list)
    findings: list[KeetaSetInfoAccountInfoValidationFindingV1] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    status: KeetaSetInfoAccountInfoFixtureStatusV1
    no_submit_performed: bool = True
    no_network_call_performed: bool = True
    no_blockchain_write_performed: bool = True
    no_private_key_handling: bool = True
    fixture_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoAccountInfoFixtureManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_account_info_fixture_manifest.v1"] = (
        "agent_arena.keeta_set_info_account_info_fixture_manifest.v1"
    )
    generated_at: datetime
    fixture_path: str
    fixture_hash: str = Field(min_length=8, max_length=200)
    fixture_size_bytes: int = Field(ge=0)
    status: KeetaSetInfoAccountInfoFixtureStateV1
    ready_for_future_explicit_submit_test: bool
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoAccountInfoFixtureBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_account_info_fixture_build_result.v1"] = (
        "agent_arena.keeta_set_info_account_info_fixture_build_result.v1"
    )
    fixture: KeetaSetInfoAccountInfoFixtureV1
    validation: KeetaSetInfoAccountInfoFixtureStatusV1
    manifest: KeetaSetInfoAccountInfoFixtureManifestV1
