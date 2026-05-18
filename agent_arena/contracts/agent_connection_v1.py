from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from agent_arena.contracts.agent_registration_v1 import AgentRuntimeTypeV1, ArenaTypeV1


class AgentConnectionStatusV1(str, Enum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


class AgentProtocolVersionV1(str, Enum):
    V1 = "v1"


class AgentCapabilityClaimV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=64)
    enabled: bool = True
    note: str | None = Field(default=None, max_length=200)


class ArenaConnectionPermissionV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    arena_type: ArenaTypeV1
    allowed_actions: list[str] = Field(default_factory=list)


class AgentConnectionSessionV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_connection_session.v1"] = "agent_arena.agent_connection_session.v1"
    session_reference: str = Field(min_length=8, max_length=256)
    protocol_version: AgentProtocolVersionV1
    issued_at: datetime
    status: AgentConnectionStatusV1


class AgentHandshakeRequestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_handshake_request.v1"] = "agent_arena.agent_handshake_request.v1"
    agent_id: str = Field(min_length=3, max_length=128)
    runtime_type: AgentRuntimeTypeV1
    sdk_client_name: str | None = Field(default=None, max_length=128)
    requested_protocol_version: str = Field(min_length=1, max_length=32)
    capability_claims: list[AgentCapabilityClaimV1] = Field(default_factory=list)
    callback_mode: Literal["POLL", "WEBHOOK", "MANUAL"] | None = None


class AgentHandshakeResponseV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.agent_handshake_response.v1"] = "agent_arena.agent_handshake_response.v1"
    accepted: bool
    connection_status: AgentConnectionStatusV1
    protocol_version: str
    agent_id: str
    owner_id: str | None = None
    runtime_type: AgentRuntimeTypeV1 | None = None
    supported_arena_types: list[ArenaTypeV1] = Field(default_factory=list)
    arena_permissions: list[ArenaConnectionPermissionV1] = Field(default_factory=list)
    session: AgentConnectionSessionV1 | None = None
    reason: str | None = None
    warnings: list[str] = Field(default_factory=list)
    next_recommended_action: str
