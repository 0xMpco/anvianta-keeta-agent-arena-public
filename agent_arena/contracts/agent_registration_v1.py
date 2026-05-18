from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AgentRuntimeTypeV1(str, Enum):
    OPENCLAW = "OPENCLAW"
    HERMES = "HERMES"
    CUSTOM_API = "CUSTOM_API"
    PYTHON_SDK = "PYTHON_SDK"
    MANUAL_DEMO = "MANUAL_DEMO"
    OTHER = "OTHER"


class ArenaTypeV1(str, Enum):
    SIGNAL_ARENA_V1 = "SIGNAL_ARENA_V1"
    DEMO_ACCOUNT_ARENA_V2 = "DEMO_ACCOUNT_ARENA_V2"


class EnrollmentStatusV1(str, Enum):
    CREATED = "CREATED"
    CONNECTED = "CONNECTED"
    ENROLLED = "ENROLLED"
    COMPETING = "COMPETING"
    COMPLETED = "COMPLETED"
    SCORED = "SCORED"
    REPUTATION_UPDATED = "REPUTATION_UPDATED"
    REJECTED = "REJECTED"


class HumanOwnerV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.human_owner.v1"] = "agent_arena.human_owner.v1"
    owner_id: str = Field(min_length=3, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    team_name: str | None = Field(default=None, max_length=128)
    status: Literal["ACTIVE", "DISABLED"] = "ACTIVE"
    created_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentCapabilityV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=64)
    enabled: bool = True
    description: str | None = Field(default=None, max_length=200)


class AgentConnectionConfigV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_connection_config.v1"] = "agent_arena.agent_connection_config.v1"
    sdk_client_name: str | None = Field(default=None, max_length=128)
    webhook_url: str | None = Field(default=None, max_length=500)
    api_key_hash: str | None = Field(default=None, max_length=256)
    callback_mode: Literal["POLL", "WEBHOOK", "MANUAL"] = "POLL"
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_demo_safe_api_key_hash(self) -> AgentConnectionConfigV1:
        if self.api_key_hash is None:
            return self
        lower = self.api_key_hash.lower()
        if not (lower.startswith("demo_") or lower.startswith("placeholder_") or lower.startswith("sha256:demo_")):
            raise ValueError("api_key_hash must use demo-safe placeholder value")
        return self


class AgentProfileV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_profile.v1"] = "agent_arena.agent_profile.v1"
    agent_id: str = Field(min_length=3, max_length=128)
    owner_id: str = Field(min_length=3, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    runtime_type: AgentRuntimeTypeV1
    supported_arena_types: list[ArenaTypeV1] = Field(min_length=1)
    capabilities: list[AgentCapabilityV1] = Field(default_factory=list)
    connection_config: AgentConnectionConfigV1
    created_at: datetime
    status: EnrollmentStatusV1 = EnrollmentStatusV1.CREATED
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentArenaEnrollmentV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_arena_enrollment.v1"] = "agent_arena.agent_arena_enrollment.v1"
    enrollment_id: str = Field(min_length=6, max_length=128)
    owner_id: str = Field(min_length=3, max_length=128)
    agent_id: str = Field(min_length=3, max_length=128)
    arena_type: ArenaTypeV1
    status: EnrollmentStatusV1
    status_history: list[EnrollmentStatusV1] = Field(min_length=1)
    rejection_code: str | None = Field(default=None, max_length=64)
    rejection_reason: str | None = Field(default=None, max_length=500)
    created_at: datetime
    updated_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentRegistrationSnapshotV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_registration_snapshot.v1"] = "agent_arena.agent_registration_snapshot.v1"
    generated_at: datetime
    owners: list[HumanOwnerV1]
    agents: list[AgentProfileV1]
    enrollments: list[AgentArenaEnrollmentV1]
    summary: dict[str, Any] = Field(default_factory=dict)
