from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class KeetaSetInfoLedgerHashesV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision_intake_ledger_hash: str = Field(min_length=8, max_length=200)
    demo_account_execution_ledger_hash: str = Field(min_length=8, max_length=200)
    performance_timeline_hash: str = Field(min_length=8, max_length=200)
    scorecard_hash: str = Field(min_length=8, max_length=200)
    leaderboard_hash: str = Field(min_length=8, max_length=200)
    public_dashboard_bundle_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoAnchorPayloadV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_anchor_payload.v1"] = "agent_arena.keeta_set_info_anchor_payload.v1"
    project: Literal["ANVIANTA"] = "ANVIANTA"
    network: Literal["keeta_testnet_placeholder"] = "keeta_testnet_placeholder"
    anchor_type: Literal["SET_INFO_METADATA"] = "SET_INFO_METADATA"
    artifact_type: Literal["PUBLIC_DASHBOARD_BUNDLE", "PERFORMANCE_PROOF_MANIFEST", "EXECUTION_LEDGER_MANIFEST"]
    artifact_hash: str = Field(min_length=8, max_length=200)
    artifact_schema_version: str = Field(min_length=3, max_length=200)
    generated_at: datetime
    ledger_hashes: KeetaSetInfoLedgerHashesV1
    note: str = Field(min_length=3, max_length=1000)
    previous_anchor_hash: str | None = Field(default=None, max_length=200)
    metadata_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoAnchorValidationResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_anchor_validation_result.v1"] = (
        "agent_arena.keeta_set_info_anchor_validation_result.v1"
    )
    valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    payload_size_bytes: int = Field(ge=0)
    max_payload_size_bytes: int = Field(ge=1)
    metadata_hash_matches: bool


class KeetaSetInfoAnchorManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_anchor_manifest.v1"] = "agent_arena.keeta_set_info_anchor_manifest.v1"
    generated_at: datetime
    payload_path: str
    payload_size_bytes: int = Field(ge=0)
    payload_hash: str = Field(min_length=8, max_length=200)
    metadata_hash: str = Field(min_length=8, max_length=200)
    validation_ok: bool
    max_payload_size_bytes: int = Field(ge=1)
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaSetInfoAnchorBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_set_info_anchor_build_result.v1"] = "agent_arena.keeta_set_info_anchor_build_result.v1"
    payload: KeetaSetInfoAnchorPayloadV1
    validation: KeetaSetInfoAnchorValidationResultV1
    manifest: KeetaSetInfoAnchorManifestV1
