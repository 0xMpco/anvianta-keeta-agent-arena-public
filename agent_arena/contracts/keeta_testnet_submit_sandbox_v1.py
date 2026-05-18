from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


KeetaTestnetSubmitSandboxStateV1 = Literal[
    "DRY_RUN_ONLY",
    "BLOCKED_BY_ENV_GATES",
    "READY_FOR_EXPLICIT_TESTNET_SUBMIT",
    "SUBMIT_ATTEMPTED",
    "SUBMIT_SUCCEEDED",
    "SUBMIT_FAILED",
    "SDK_METHOD_UNAVAILABLE",
    "INVALID_APPROVAL_ARTIFACT",
    "INVALID_PAYLOAD",
]


class KeetaTestnetSubmitSandboxSafetyGateV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_sandbox_safety_gate.v1"] = (
        "agent_arena.keeta_testnet_submit_sandbox_safety_gate.v1"
    )
    gate_id: str = Field(min_length=3, max_length=200)
    passed: bool
    message: str = Field(min_length=3, max_length=500)
    details: dict[str, Any] = Field(default_factory=dict)


class KeetaTestnetSubmitSandboxRequestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_sandbox_request.v1"] = (
        "agent_arena.keeta_testnet_submit_sandbox_request.v1"
    )
    project: Literal["ANVIANTA"] = "ANVIANTA"
    requested_at: datetime
    mode: Literal["DRY_RUN_ONLY", "EXPLICIT_TESTNET_SUBMIT_ENABLED"] = "DRY_RUN_ONLY"
    submit_attempt_requested: bool = False
    explicit_human_approval_marker: str | None = Field(default=None, max_length=200)
    source_payload_schema_version: str = Field(min_length=3, max_length=200)
    source_submit_plan_schema_version: str = Field(min_length=3, max_length=200)
    source_readiness_gate_schema_version: str = Field(min_length=3, max_length=200)
    source_dry_run_schema_version: str = Field(min_length=3, max_length=200)
    source_approval_artifact_schema_version: str = Field(min_length=3, max_length=200)
    payload_hash: str = Field(min_length=8, max_length=200)
    metadata_hash: str = Field(min_length=8, max_length=200)
    submit_plan_hash: str = Field(min_length=8, max_length=200)
    readiness_gate_hash: str = Field(min_length=8, max_length=200)
    dry_run_hash: str = Field(min_length=8, max_length=200)
    approval_artifact_hash: str = Field(min_length=8, max_length=200)
    readiness_gate_status: str = Field(min_length=3, max_length=200)
    dry_run_status: str = Field(min_length=3, max_length=200)
    approval_artifact_status: str = Field(min_length=3, max_length=200)
    payload: dict[str, Any] = Field(default_factory=dict)
    submit_plan: dict[str, Any] = Field(default_factory=dict)
    readiness_gate: dict[str, Any] = Field(default_factory=dict)
    dry_run: dict[str, Any] = Field(default_factory=dict)
    approval_artifact: dict[str, Any] = Field(default_factory=dict)
    payload_wiring: dict[str, Any] = Field(default_factory=dict)


class KeetaTestnetSubmitSandboxStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_sandbox_status.v1"] = (
        "agent_arena.keeta_testnet_submit_sandbox_status.v1"
    )
    status: KeetaTestnetSubmitSandboxStateV1
    valid: bool
    dry_run_only: bool
    blocked_by_env_gates: bool
    ready_for_explicit_testnet_submit: bool
    submit_attempted: bool
    submit_succeeded: bool
    submit_failed: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class KeetaTestnetSubmitSandboxReceiptV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_sandbox_receipt.v1"] = (
        "agent_arena.keeta_testnet_submit_sandbox_receipt.v1"
    )
    attempted_at: datetime | None = None
    target_network: str = Field(min_length=3, max_length=200)
    sdk_method: str = Field(min_length=3, max_length=200)
    payload_hash: str = Field(min_length=8, max_length=200)
    metadata_hash: str = Field(min_length=8, max_length=200)
    tx_hash: str | None = Field(default=None, max_length=500)
    raw_receipt_summary: dict[str, Any] | None = None
    error_summary: str | None = Field(default=None, max_length=2000)


class KeetaTestnetSubmitSandboxResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_sandbox_result.v1"] = (
        "agent_arena.keeta_testnet_submit_sandbox_result.v1"
    )
    project: Literal["ANVIANTA"] = "ANVIANTA"
    generated_at: datetime
    mode: Literal["DRY_RUN_ONLY", "EXPLICIT_TESTNET_SUBMIT_ENABLED"] = "DRY_RUN_ONLY"
    status: KeetaTestnetSubmitSandboxStatusV1
    env_gate_summary: dict[str, bool] = Field(default_factory=dict)
    sdk_method_discovery: dict[str, Any] = Field(default_factory=dict)
    payload_wiring_preview: dict[str, Any] = Field(default_factory=dict)
    safety_gates: list[KeetaTestnetSubmitSandboxSafetyGateV1] = Field(default_factory=list)
    receipt: KeetaTestnetSubmitSandboxReceiptV1
    no_private_key_stored: bool = True
    no_sensitive_env_values_exported: bool = True
    no_automatic_submit: bool = True
    no_background_jobs: bool = True
    no_mainnet_mode: bool = True
    sandbox_hash: str = Field(min_length=8, max_length=200)


class KeetaTestnetSubmitSandboxManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_sandbox_manifest.v1"] = (
        "agent_arena.keeta_testnet_submit_sandbox_manifest.v1"
    )
    generated_at: datetime
    result_path: str
    result_hash: str = Field(min_length=8, max_length=200)
    result_size_bytes: int = Field(ge=0)
    status: KeetaTestnetSubmitSandboxStateV1
    mode: Literal["DRY_RUN_ONLY", "EXPLICIT_TESTNET_SUBMIT_ENABLED"] = "DRY_RUN_ONLY"
    submit_attempted: bool
    tx_hash: str | None = Field(default=None, max_length=500)
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaTestnetSubmitSandboxBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_sandbox_build_result.v1"] = (
        "agent_arena.keeta_testnet_submit_sandbox_build_result.v1"
    )
    request: KeetaTestnetSubmitSandboxRequestV1
    result: KeetaTestnetSubmitSandboxResultV1
    validation: KeetaTestnetSubmitSandboxStatusV1
    manifest: KeetaTestnetSubmitSandboxManifestV1
