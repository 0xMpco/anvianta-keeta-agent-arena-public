from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.agent_decision_submission_v1 import AgentDecisionSubmissionRecordV1
from agent_arena.contracts.agent_registration_v1 import ArenaTypeV1


class DecisionExecutionModeV1(str, Enum):
    DRY_RUN = "DRY_RUN"
    DISABLED = "DISABLED"
    FUTURE_EXECUTION_PLACEHOLDER = "FUTURE_EXECUTION_PLACEHOLDER"


class DecisionExecutionRouteStatusV1(str, Enum):
    ROUTABLE = "ROUTABLE"
    NOT_ROUTABLE = "NOT_ROUTABLE"
    REJECTED_INTAKE = "REJECTED_INTAKE"
    UNSUPPORTED_ARENA = "UNSUPPORTED_ARENA"
    UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"
    EXECUTION_DISABLED = "EXECUTION_DISABLED"


class DecisionExecutionTargetV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    arena_type: ArenaTypeV1
    target_id: str = Field(min_length=3, max_length=128)
    execution_interface: str = Field(min_length=3, max_length=128)
    supports_execution: bool = False
    mutation_allowed: bool = False


class DecisionExecutionDryRunPlanV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.decision_execution_dry_run_plan.v1"] = "agent_arena.decision_execution_dry_run_plan.v1"
    plan_id: str = Field(min_length=3, max_length=128)
    mode: Literal["DRY_RUN"] = "DRY_RUN"
    would_execute: bool
    mutation_allowed: bool = False
    no_arena_state_mutation: bool = True
    no_balance_mutation: bool = True
    no_keeta_call: bool = True
    planned_target: DecisionExecutionTargetV1
    planned_action: str = Field(min_length=1, max_length=128)
    notes: str = Field(min_length=1, max_length=500)
    plan_hash: str = Field(min_length=8, max_length=200)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DecisionExecutionRouteRequestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.decision_execution_route_request.v1"] = "agent_arena.decision_execution_route_request.v1"
    submission_record: AgentDecisionSubmissionRecordV1
    mode: DecisionExecutionModeV1 = DecisionExecutionModeV1.DRY_RUN
    requested_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)


class DecisionExecutionRouteResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.decision_execution_route_result.v1"] = "agent_arena.decision_execution_route_result.v1"
    mode: DecisionExecutionModeV1
    route_status: DecisionExecutionRouteStatusV1
    routable: bool
    submission_record_id: str
    submission_hash: str
    decision_id: str
    agent_id: str
    enrollment_id: str
    arena_type: str
    action: str
    target: DecisionExecutionTargetV1 | None = None
    dry_run_plan: DecisionExecutionDryRunPlanV1 | None = None
    reason: str = Field(min_length=1, max_length=500)
    requested_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)
    route_result_hash: str = Field(min_length=8, max_length=200)


class DecisionExecutionRouterManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.decision_execution_router_manifest.v1"] = "agent_arena.decision_execution_router_manifest.v1"
    generated_at: datetime
    mode: DecisionExecutionModeV1
    total_records: int = Field(ge=0)
    routable_count: int = Field(ge=0)
    non_routable_count: int = Field(ge=0)
    status_counts: dict[str, int] = Field(default_factory=dict)
    route_result_hashes: list[str] = Field(default_factory=list)
    dry_run_only: bool
    manifest_hash: str = Field(min_length=8, max_length=200)
    metadata: dict[str, Any] = Field(default_factory=dict)
