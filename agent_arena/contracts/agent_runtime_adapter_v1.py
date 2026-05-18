from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.agent_registration_v1 import AgentRuntimeTypeV1, ArenaTypeV1


class AgentRuntimeConnectionModeV1(str, Enum):
    LOCAL_SDK = "LOCAL_SDK"
    LOCAL_API = "LOCAL_API"
    LOCAL_WEBHOOK = "LOCAL_WEBHOOK"
    MANUAL = "MANUAL"
    PLACEHOLDER = "PLACEHOLDER"


class AgentRuntimeCallbackModeV1(str, Enum):
    POLL = "POLL"
    WEBHOOK = "WEBHOOK"
    MANUAL = "MANUAL"


class AgentRuntimeDecisionSubmitModeV1(str, Enum):
    SDK_SUBMIT_DECISION = "SDK_SUBMIT_DECISION"
    API_POST_DECISION = "API_POST_DECISION"
    MANUAL_ENTRY = "MANUAL_ENTRY"
    PLACEHOLDER = "PLACEHOLDER"


class RuntimeHandshakeRequirementV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    required: bool
    reason: str


class RuntimeDecisionShapeSummaryV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    examples: list[str] = Field(default_factory=list)


class RuntimeLimitationV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    detail: str


class RuntimeFutureIntegrationNoteV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    detail: str


class AgentRuntimeAdapterSpecV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_runtime_adapter_spec.v1"] = "agent_arena.agent_runtime_adapter_spec.v1"
    runtime_type: AgentRuntimeTypeV1
    display_name: str
    short_description: str
    connection_modes: list[AgentRuntimeConnectionModeV1] = Field(default_factory=list)
    callback_modes: list[AgentRuntimeCallbackModeV1] = Field(default_factory=list)
    supported_protocol_versions: list[str] = Field(default_factory=list)
    supported_arena_types: list[ArenaTypeV1] = Field(default_factory=list)
    handshake_requirement: RuntimeHandshakeRequirementV1
    decision_submit_modes: list[AgentRuntimeDecisionSubmitModeV1] = Field(default_factory=list)
    expected_payload_summary: RuntimeDecisionShapeSummaryV1
    current_limitations: list[RuntimeLimitationV1] = Field(default_factory=list)
    future_notes: list[RuntimeFutureIntegrationNoteV1] = Field(default_factory=list)


class AgentRuntimeAdapterCatalogV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_runtime_adapter_catalog.v1"] = "agent_arena.agent_runtime_adapter_catalog.v1"
    generated_at: datetime
    specs: list[AgentRuntimeAdapterSpecV1] = Field(default_factory=list)
    disclaimers: list[str] = Field(default_factory=list)
