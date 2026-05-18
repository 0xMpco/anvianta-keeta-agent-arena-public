from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


KeetaTestnetSubmitPreflightCheckStatusV1 = Literal[
    "PENDING_MANUAL",
    "SATISFIED_FROM_ARTIFACT",
    "FAILED_FROM_ARTIFACT",
]


class KeetaTestnetSubmitRunbookStepV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_runbook_step.v1"] = (
        "agent_arena.keeta_testnet_submit_runbook_step.v1"
    )
    step_id: str = Field(min_length=3, max_length=200)
    title: str = Field(min_length=3, max_length=200)
    phase: Literal["PREPARE", "DRY_RUN", "MANUAL_SUBMIT", "POST_SUBMIT"]
    action: str = Field(min_length=3, max_length=2000)
    command_template: str | None = Field(default=None, max_length=2000)
    manual_only: bool = True
    expected_result: str = Field(min_length=3, max_length=2000)
    failure_action: str = Field(min_length=3, max_length=2000)


class KeetaTestnetSubmitPreflightCheckV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_preflight_check.v1"] = (
        "agent_arena.keeta_testnet_submit_preflight_check.v1"
    )
    check_id: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=2000)
    required: bool = True
    status: KeetaTestnetSubmitPreflightCheckStatusV1 = "PENDING_MANUAL"
    evidence_required: str = Field(min_length=3, max_length=2000)


class KeetaTestnetSubmitStopConditionV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_stop_condition.v1"] = (
        "agent_arena.keeta_testnet_submit_stop_condition.v1"
    )
    condition_id: str = Field(min_length=3, max_length=200)
    condition: str = Field(min_length=3, max_length=2000)
    severity: Literal["BLOCKER", "WARNING"] = "BLOCKER"
    stop_immediately: bool = True
    action: str = Field(min_length=3, max_length=2000)


class KeetaTestnetSubmitEvidenceChecklistV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_evidence_checklist.v1"] = (
        "agent_arena.keeta_testnet_submit_evidence_checklist.v1"
    )
    evidence_items: list[str] = Field(default_factory=list)
    capture_command_templates: list[str] = Field(default_factory=list)
    redaction_required: bool = True
    forbidden_markers: list[str] = Field(default_factory=list)


class KeetaTestnetSubmitRunbookV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_runbook.v1"] = "agent_arena.keeta_testnet_submit_runbook.v1"
    project: Literal["ANVIANTA"] = "ANVIANTA"
    generated_at: datetime
    runbook_version: Literal["v1"] = "v1"
    current_status: dict[str, Any] = Field(default_factory=dict)
    required_env_gate_names: list[str] = Field(default_factory=list)
    required_local_artifacts: list[str] = Field(default_factory=list)
    required_manual_checks: list[KeetaTestnetSubmitPreflightCheckV1] = Field(default_factory=list)
    selected_payload_candidate_type: Literal["METADATA_STRING"] = "METADATA_STRING"
    selected_payload_candidate_id: str | None = Field(default=None, max_length=200)
    expected_sdk_method: Literal["UserClient.setInfo"] = "UserClient.setInfo"
    expected_payload_shape: dict[str, Any] = Field(default_factory=dict)
    dry_run_command: str = Field(min_length=3, max_length=2000)
    explicit_submit_command_template: str = Field(min_length=3, max_length=2000)
    explicit_submit_manual_only: bool = True
    steps: list[KeetaTestnetSubmitRunbookStepV1] = Field(default_factory=list)
    stop_conditions: list[KeetaTestnetSubmitStopConditionV1] = Field(default_factory=list)
    evidence_checklist: KeetaTestnetSubmitEvidenceChecklistV1
    post_submit_verification_checklist: list[KeetaTestnetSubmitPreflightCheckV1] = Field(default_factory=list)
    strict_warnings: list[str] = Field(default_factory=list)
    no_submit_performed: bool = True
    no_network_call_performed: bool = True
    no_blockchain_write_performed: bool = True
    no_private_key_handling: bool = True
    runbook_hash: str = Field(min_length=8, max_length=200)


class KeetaTestnetSubmitRunbookManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_runbook_manifest.v1"] = (
        "agent_arena.keeta_testnet_submit_runbook_manifest.v1"
    )
    generated_at: datetime
    runbook_path: str
    runbook_hash: str = Field(min_length=8, max_length=200)
    runbook_size_bytes: int = Field(ge=0)
    selected_payload_candidate_type: Literal["METADATA_STRING"] = "METADATA_STRING"
    expected_sdk_method: Literal["UserClient.setInfo"] = "UserClient.setInfo"
    manifest_hash: str = Field(min_length=8, max_length=200)


class KeetaTestnetSubmitRunbookBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_testnet_submit_runbook_build_result.v1"] = (
        "agent_arena.keeta_testnet_submit_runbook_build_result.v1"
    )
    runbook: KeetaTestnetSubmitRunbookV1
    validation: dict[str, Any] = Field(default_factory=dict)
    manifest: KeetaTestnetSubmitRunbookManifestV1
