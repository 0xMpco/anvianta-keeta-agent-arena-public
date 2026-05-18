from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class FrontendApiPayloadSectionV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section_key: str = Field(min_length=3, max_length=120)
    title: str = Field(min_length=3, max_length=200)
    purpose: str = Field(min_length=3, max_length=600)
    expected_top_level_fields: list[str] = Field(default_factory=list)
    frontend_rendering_notes: list[str] = Field(default_factory=list)


class FrontendApiEndpointContractV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    endpoint_id: str = Field(min_length=3, max_length=160)
    method: Literal["GET"]
    path: str = Field(min_length=3, max_length=200)
    purpose: str = Field(min_length=3, max_length=600)
    expected_top_level_fields: list[str] = Field(default_factory=list)
    response_shape_summary: list[str] = Field(default_factory=list)
    payload_sections: list[FrontendApiPayloadSectionV1] = Field(default_factory=list)
    frontend_rendering_notes: list[str] = Field(default_factory=list)
    local_only_limitations: list[str] = Field(default_factory=list)
    safety_flags: dict[str, bool] = Field(default_factory=dict)
    artifact_paths: list[str] = Field(default_factory=list)


class FrontendApiSafetySummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    local_only: bool
    read_only_contract: bool
    no_submit: bool
    no_network_calls: bool
    no_blockchain_writes: bool
    no_private_key_handling: bool
    no_auth_added: bool
    no_trading_flow_changes: bool
    local_limitations: list[str] = Field(default_factory=list)


class FrontendApiContractSnapshotV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.frontend_api_contract_snapshot.v1"] = (
        "agent_arena.frontend_api_contract_snapshot.v1"
    )
    generated_at: datetime
    snapshot_hash: str = Field(min_length=8, max_length=200)
    recommended_primary_endpoint: str = Field(min_length=3, max_length=200)
    endpoint_count: int = Field(ge=1)
    endpoints: list[FrontendApiEndpointContractV1] = Field(default_factory=list)
    response_shape_summaries: list[str] = Field(default_factory=list)
    recommended_page_mapping: dict[str, list[str]] = Field(default_factory=dict)
    safety_summary: FrontendApiSafetySummaryV1
    known_local_only_limitations: list[str] = Field(default_factory=list)
    artifact_paths: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class FrontendApiContractManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.frontend_api_contract_snapshot_manifest.v1"] = (
        "agent_arena.frontend_api_contract_snapshot_manifest.v1"
    )
    generated_at: datetime
    snapshot_path: str
    endpoint_count: int = Field(ge=1)
    snapshot_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class FrontendApiContractBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.frontend_api_contract_snapshot_build_result.v1"] = (
        "agent_arena.frontend_api_contract_snapshot_build_result.v1"
    )
    snapshot: FrontendApiContractSnapshotV1
    manifest: FrontendApiContractManifestV1
