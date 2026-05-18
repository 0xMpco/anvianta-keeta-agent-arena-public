from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.agent_decision_submission_v1 import AgentDecisionSubmissionRecordV1
from agent_arena.contracts.decision_execution_router_v1 import DecisionExecutionRouteResultV1


class DemoAccountExecutionModeV1(str, Enum):
    LOCAL_SIMULATION = "LOCAL_SIMULATION"
    DRY_RUN_ONLY = "DRY_RUN_ONLY"
    DISABLED = "DISABLED"


class DemoAccountExecutionStatusV1(str, Enum):
    EXECUTED_LOCAL_SIMULATION = "EXECUTED_LOCAL_SIMULATION"
    DRY_RUN_ONLY = "DRY_RUN_ONLY"
    EXECUTION_DISABLED = "EXECUTION_DISABLED"
    REJECTED = "REJECTED"


class DemoAccountExecutionMutationSummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mutated: bool
    local_simulation_only: bool = True
    engine_invoked: bool
    no_live_trading: bool = True
    no_blockchain_writes: bool = True
    no_real_money: bool = True
    notes: str = Field(min_length=1, max_length=500)


class DemoAccountExecutionRequestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_account_execution_request.v1"] = "agent_arena.demo_account_execution_request.v1"
    mode: DemoAccountExecutionModeV1
    submission_record: AgentDecisionSubmissionRecordV1
    route_result: DecisionExecutionRouteResultV1
    execution_payload: dict[str, Any] = Field(default_factory=dict)
    market_prices: dict[str, str | float | int] = Field(default_factory=dict)
    requested_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)


class DemoAccountExecutionResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_account_execution_result.v1"] = "agent_arena.demo_account_execution_result.v1"
    mode: DemoAccountExecutionModeV1
    status: DemoAccountExecutionStatusV1
    accepted: bool
    agent_id: str
    decision_id: str
    submission_record_id: str
    route_result_hash: str
    reason: str = Field(min_length=1, max_length=500)
    action: str
    market: str
    mutation_summary: DemoAccountExecutionMutationSummaryV1
    before_account_snapshot: dict[str, Any] | None = None
    after_account_snapshot: dict[str, Any] | None = None
    engine_fill: dict[str, Any] | None = None
    engine_snapshot: dict[str, Any] | None = None
    requested_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)
    execution_result_hash: str = Field(min_length=8, max_length=200)


class DemoAccountExecutionAdapterManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.demo_account_execution_adapter_manifest.v1"] = (
        "agent_arena.demo_account_execution_adapter_manifest.v1"
    )
    generated_at: datetime
    total_requests: int = Field(ge=0)
    executed_count: int = Field(ge=0)
    dry_run_count: int = Field(ge=0)
    disabled_count: int = Field(ge=0)
    rejected_count: int = Field(ge=0)
    status_counts: dict[str, int] = Field(default_factory=dict)
    result_hashes: list[str] = Field(default_factory=list)
    manifest_hash: str = Field(min_length=8, max_length=200)
    metadata: dict[str, Any] = Field(default_factory=dict)
