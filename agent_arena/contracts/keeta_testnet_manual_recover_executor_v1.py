from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


KeetaTestnetManualRecoverStateV1 = Literal[
    "DRY_RUN_ONLY",
    "BLOCKED_BY_ENV_GATES",
    "BLOCKED_MISSING_SIGNER_CONFIG",
    "BLOCKED_INVALID_SIGNER_FORMAT",
    "BLOCKED_NOT_RECOVERABLE_SUBMIT_STATE",
    "SDK_METHOD_UNAVAILABLE",
    "RECOVER_ATTEMPTED",
    "RECOVER_SUCCEEDED",
    "RECOVER_FAILED",
    "RECOVER_TIMEOUT",
    "RECOVER_INTERRUPTED",
]


class KeetaTestnetManualRecoverSafetyGateV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_recover_safety_gate.v1"] = (
        "agent_arena.keeta_testnet_manual_recover_safety_gate.v1"
    )
    gate_id: str = Field(min_length=3, max_length=200)
    passed: bool
    message: str = Field(min_length=3, max_length=1000)
    details: dict[str, Any] = Field(default_factory=dict)


class KeetaTestnetManualRecoverRequestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_recover_request.v1"] = (
        "agent_arena.keeta_testnet_manual_recover_request.v1"
    )
    project: Literal["ANVIANTA"] = "ANVIANTA"
    requested_at: datetime
    attempt_recover: bool = False
    source_manual_submit_result_path: str = Field(min_length=3, max_length=500)
    source_manual_submit_result_schema_version: str = Field(min_length=3, max_length=200)
    source_manual_submit_result_hash: str = Field(min_length=8, max_length=200)
    source_manual_submit_status: str = Field(min_length=3, max_length=200)
    source_manual_submit_failure_class: str | None = Field(default=None, max_length=200)
    source_manual_submit_tx_hash: str | None = Field(default=None, max_length=500)
    equivalent_incomplete_vote_staple_state: bool = False
    expected_sdk_method: str = Field(min_length=3, max_length=200)
    env_gate_summary: dict[str, bool] = Field(default_factory=dict)
    signer_config_presence: dict[str, bool] = Field(default_factory=dict)
    signer_seed_format_expected: str = Field(min_length=3, max_length=500)


class KeetaTestnetManualRecoverReceiptV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_recover_receipt.v1"] = (
        "agent_arena.keeta_testnet_manual_recover_receipt.v1"
    )
    attempted_at: datetime | None = None
    target_network: Literal["testnet"] = "testnet"
    sdk_method: Literal["UserClient.recover"] = "UserClient.recover"
    recover_attempted: bool = False
    recover_succeeded: bool = False
    tx_hash: str | None = Field(default=None, max_length=500)
    receipt_status: str | None = Field(default=None, max_length=500)
    error_summary: str | None = Field(default=None, max_length=2000)


class KeetaTestnetManualRecoverStatusV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_recover_status.v1"] = (
        "agent_arena.keeta_testnet_manual_recover_status.v1"
    )
    status: KeetaTestnetManualRecoverStateV1
    valid: bool
    dry_run_only: bool
    blocked: bool
    recover_attempted: bool
    recover_succeeded: bool
    recover_failed: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class KeetaTestnetManualRecoverResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_recover_result.v1"] = (
        "agent_arena.keeta_testnet_manual_recover_result.v1"
    )
    project: Literal["ANVIANTA"] = "ANVIANTA"
    generated_at: datetime
    request: KeetaTestnetManualRecoverRequestV1
    status: KeetaTestnetManualRecoverStatusV1
    safety_gates: list[KeetaTestnetManualRecoverSafetyGateV1] = Field(default_factory=list)
    receipt: KeetaTestnetManualRecoverReceiptV1
    no_private_key_stored: bool = True
    no_sensitive_env_values_exported: bool = True
    manual_cli_only: bool = True
    no_api_recover_endpoint: bool = True
    no_dashboard_recover_button: bool = True
    no_background_jobs: bool = True
    no_mainnet_mode: bool = True
    no_automatic_retry: bool = True
    one_command_one_attempt_only: bool = True
    result_hash: str = Field(min_length=8, max_length=200)


class KeetaTestnetManualRecoverManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_recover_manifest.v1"] = (
        "agent_arena.keeta_testnet_manual_recover_manifest.v1"
    )
    generated_at: datetime
    result_path: str
    result_hash: str = Field(min_length=8, max_length=200)
    result_size_bytes: int = Field(ge=0)
    status: KeetaTestnetManualRecoverStateV1
    recover_attempted: bool
    recover_succeeded: bool
    tx_hash: str | None = Field(default=None, max_length=500)
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaTestnetManualRecoverBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_manual_recover_build_result.v1"] = (
        "agent_arena.keeta_testnet_manual_recover_build_result.v1"
    )
    result: KeetaTestnetManualRecoverResultV1
    validation: KeetaTestnetManualRecoverStatusV1
    manifest: KeetaTestnetManualRecoverManifestV1
