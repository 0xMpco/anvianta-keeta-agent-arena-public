from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


KeetaTestnetManualSubmitStateV1 = Literal[
    "DRY_RUN_ONLY",
    "BLOCKED_BY_ENV_GATES",
    "BLOCKED_BY_PREFLIGHT",
    "BLOCKED_MISSING_SIGNER_CONFIG",
    "BLOCKED_INVALID_SIGNER_FORMAT",
    "BLOCKED_UNSAFE_PAYLOAD",
    "SDK_METHOD_UNAVAILABLE",
    "SUBMIT_ATTEMPTED",
    "SUBMIT_SUCCEEDED",
    "SUBMIT_FAILED",
    "SUBMIT_TIMEOUT",
    "SUBMIT_INTERRUPTED",
]


class KeetaTestnetManualSubmitSafetyGateV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_submit_safety_gate.v1"] = (
        "agent_arena.keeta_testnet_manual_submit_safety_gate.v1"
    )
    gate_id: str = Field(min_length=3, max_length=200)
    passed: bool
    message: str = Field(min_length=3, max_length=1000)
    details: dict[str, Any] = Field(default_factory=dict)


class KeetaTestnetManualSubmitRequestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_submit_request.v1"] = (
        "agent_arena.keeta_testnet_manual_submit_request.v1"
    )
    project: Literal["ANVIANTA"] = "ANVIANTA"
    requested_at: datetime
    attempt_submit: bool = False
    source_preflight_snapshot_schema_version: str = Field(min_length=3, max_length=200)
    source_preflight_snapshot_hash: str = Field(min_length=8, max_length=200)
    preflight_status: str = Field(min_length=3, max_length=200)
    payload_hash: str = Field(min_length=8, max_length=200)
    metadata_hash: str = Field(min_length=8, max_length=200)
    selected_payload_candidate_type: str = Field(min_length=3, max_length=200)
    expected_sdk_method: str = Field(min_length=3, max_length=200)
    payload_wiring_status: str = Field(min_length=3, max_length=200)
    payload_wiring_hash: str = Field(min_length=8, max_length=200)
    payload_wiring_valid: bool
    env_gate_summary: dict[str, bool] = Field(default_factory=dict)
    signer_config_presence: dict[str, bool] = Field(default_factory=dict)
    signer_seed_format_expected: str = Field(min_length=3, max_length=500)


class KeetaTestnetManualSubmitReceiptV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_submit_receipt.v1"] = (
        "agent_arena.keeta_testnet_manual_submit_receipt.v1"
    )
    attempted_at: datetime | None = None
    target_network: Literal["testnet"] = "testnet"
    sdk_method: Literal["UserClient.setInfo"] = "UserClient.setInfo"
    payload_hash: str = Field(min_length=8, max_length=200)
    metadata_hash: str = Field(min_length=8, max_length=200)
    tx_hash: str | None = Field(default=None, max_length=500)
    receipt_status: str | None = Field(default=None, max_length=500)
    error_summary: str | None = Field(default=None, max_length=2000)


class KeetaTestnetManualSubmitStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_submit_status.v1"] = (
        "agent_arena.keeta_testnet_manual_submit_status.v1"
    )
    status: KeetaTestnetManualSubmitStateV1
    valid: bool
    dry_run_only: bool
    blocked: bool
    submit_attempted: bool
    submit_succeeded: bool
    submit_failed: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class KeetaTestnetManualSubmitResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_submit_result.v1"] = (
        "agent_arena.keeta_testnet_manual_submit_result.v1"
    )
    project: Literal["ANVIANTA"] = "ANVIANTA"
    generated_at: datetime
    request: KeetaTestnetManualSubmitRequestV1
    status: KeetaTestnetManualSubmitStatusV1
    safety_gates: list[KeetaTestnetManualSubmitSafetyGateV1] = Field(default_factory=list)
    receipt: KeetaTestnetManualSubmitReceiptV1
    no_private_key_stored: bool = True
    no_sensitive_env_values_exported: bool = True
    manual_cli_only: bool = True
    no_api_submit_endpoint: bool = True
    no_dashboard_submit_button: bool = True
    no_background_jobs: bool = True
    no_mainnet_mode: bool = True
    result_hash: str = Field(min_length=8, max_length=200)


class KeetaTestnetManualSubmitManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_submit_manifest.v1"] = (
        "agent_arena.keeta_testnet_manual_submit_manifest.v1"
    )
    generated_at: datetime
    result_path: str
    result_hash: str = Field(min_length=8, max_length=200)
    result_size_bytes: int = Field(ge=0)
    status: KeetaTestnetManualSubmitStateV1
    submit_attempted: bool
    tx_hash: str | None = Field(default=None, max_length=500)
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaTestnetManualSubmitBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_submit_build_result.v1"] = (
        "agent_arena.keeta_testnet_manual_submit_build_result.v1"
    )
    result: KeetaTestnetManualSubmitResultV1
    validation: KeetaTestnetManualSubmitStatusV1
    manifest: KeetaTestnetManualSubmitManifestV1
