from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


KeetaTestnetSubmitPreflightStateV1 = Literal[
    "NOT_READY",
    "READY_FOR_MANUAL_REVIEW",
    "READY_FOR_MANUAL_TESTNET_ATTEMPT",
    "BLOCKED",
    "PLACEHOLDER_ONLY",
]


class KeetaTestnetSubmitPreflightCheckV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_preflight_check.v1"] = (
        "agent_arena.keeta_testnet_submit_preflight_check.v1"
    )
    check_id: str = Field(min_length=3, max_length=200)
    passed: bool
    severity: Literal["INFO", "WARNING", "ERROR"] = "INFO"
    message: str = Field(min_length=3, max_length=2000)
    details: dict[str, Any] = Field(default_factory=dict)


class KeetaTestnetSubmitPreflightEnvGateSummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_preflight_env_gate_summary.v1"] = (
        "agent_arena.keeta_testnet_submit_preflight_env_gate_summary.v1"
    )
    gate_names: list[str] = Field(default_factory=list)
    gate_states: dict[str, bool] = Field(default_factory=dict)
    all_true: bool


class KeetaTestnetSubmitPreflightStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_preflight_status.v1"] = (
        "agent_arena.keeta_testnet_submit_preflight_status.v1"
    )
    status: KeetaTestnetSubmitPreflightStateV1
    valid: bool
    blocked: bool
    ready_for_manual_review: bool
    ready_for_manual_testnet_attempt: bool
    not_ready: bool
    placeholder_only: bool
    checks: list[KeetaTestnetSubmitPreflightCheckV1] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class KeetaTestnetSubmitPreflightSnapshotV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_preflight_snapshot.v1"] = (
        "agent_arena.keeta_testnet_submit_preflight_snapshot.v1"
    )
    project: Literal["ANVIANTA"] = "ANVIANTA"
    generated_at: datetime
    runbook_hash: str = Field(min_length=8, max_length=200)
    runbook_manifest_hash: str = Field(min_length=8, max_length=200)
    sandbox_hash: str = Field(min_length=8, max_length=200)
    sandbox_status: str = Field(min_length=3, max_length=200)
    sdk_call_shape_hash: str = Field(min_length=8, max_length=200)
    sdk_call_shape_status: str = Field(min_length=3, max_length=200)
    account_info_fixture_hash: str = Field(min_length=8, max_length=200)
    account_info_fixture_status: str = Field(min_length=3, max_length=200)
    payload_wiring_hash: str = Field(min_length=8, max_length=200)
    payload_wiring_status: str = Field(min_length=3, max_length=200)
    selected_payload_candidate_type: Literal["METADATA_STRING"] = "METADATA_STRING"
    selected_payload_candidate_id: str | None = Field(default=None, max_length=200)
    expected_sdk_method: Literal["UserClient.setInfo"] = "UserClient.setInfo"
    env_gates: KeetaTestnetSubmitPreflightEnvGateSummaryV1
    stop_conditions_summary: dict[str, Any] = Field(default_factory=dict)
    readiness_classification: str = Field(min_length=3, max_length=200)
    no_submit_confirmation: dict[str, bool] = Field(default_factory=dict)
    status: KeetaTestnetSubmitPreflightStatusV1
    preflight_snapshot_hash: str = Field(min_length=8, max_length=200)


class KeetaTestnetSubmitPreflightManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_preflight_manifest.v1"] = (
        "agent_arena.keeta_testnet_submit_preflight_manifest.v1"
    )
    generated_at: datetime
    preflight_snapshot_path: str
    preflight_snapshot_hash: str = Field(min_length=8, max_length=200)
    preflight_snapshot_size_bytes: int = Field(ge=0)
    status: KeetaTestnetSubmitPreflightStateV1
    selected_payload_candidate_type: Literal["METADATA_STRING"] = "METADATA_STRING"
    expected_sdk_method: Literal["UserClient.setInfo"] = "UserClient.setInfo"
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaTestnetSubmitPreflightBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_preflight_build_result.v1"] = (
        "agent_arena.keeta_testnet_submit_preflight_build_result.v1"
    )
    snapshot: KeetaTestnetSubmitPreflightSnapshotV1
    validation: KeetaTestnetSubmitPreflightStatusV1
    manifest: KeetaTestnetSubmitPreflightManifestV1
