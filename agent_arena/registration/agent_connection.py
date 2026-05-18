from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from agent_arena.contracts.agent_connection_v1 import (
    AgentConnectionSessionV1,
    AgentConnectionStatusV1,
    AgentHandshakeRequestV1,
    AgentHandshakeResponseV1,
    AgentProtocolVersionV1,
    ArenaConnectionPermissionV1,
)
from agent_arena.contracts.agent_registration_v1 import AgentProfileV1, ArenaTypeV1


SIGNAL_ARENA_V1_ALLOWED_ACTIONS = ["LONG", "SHORT", "CLOSE", "NO_TRADE"]
DEMO_ACCOUNT_ARENA_V2_ALLOWED_ACTIONS = [
    "OPEN_LONG",
    "OPEN_SHORT",
    "INCREASE",
    "REDUCE",
    "CLOSE",
    "HOLD",
    "SET_STOP_LOSS",
    "SET_TAKE_PROFIT",
]


@dataclass(frozen=True)
class HandshakeValidationResultV1:
    accepted: bool
    code: str
    reason: str
    warnings: list[str]
    agent: AgentProfileV1 | None


def _supported_protocol_versions() -> set[str]:
    return {AgentProtocolVersionV1.V1.value}


def _normalize_protocol_version(raw: str) -> str:
    return raw.strip().lower()


def _permissions_for_agent(agent: AgentProfileV1) -> list[ArenaConnectionPermissionV1]:
    rows: list[ArenaConnectionPermissionV1] = []
    for arena_type in agent.supported_arena_types:
        if arena_type == ArenaTypeV1.SIGNAL_ARENA_V1:
            rows.append(ArenaConnectionPermissionV1(arena_type=arena_type, allowed_actions=SIGNAL_ARENA_V1_ALLOWED_ACTIONS))
        elif arena_type == ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2:
            rows.append(ArenaConnectionPermissionV1(arena_type=arena_type, allowed_actions=DEMO_ACCOUNT_ARENA_V2_ALLOWED_ACTIONS))
    return rows


def validate_handshake_request(
    *,
    request: AgentHandshakeRequestV1,
    agents_by_id: dict[str, AgentProfileV1],
) -> HandshakeValidationResultV1:
    agent = agents_by_id.get(request.agent_id)
    if agent is None:
        return HandshakeValidationResultV1(False, "UNKNOWN_AGENT", "agent_id is not registered", [], None)

    if request.runtime_type != agent.runtime_type:
        return HandshakeValidationResultV1(
            False,
            "RUNTIME_TYPE_MISMATCH",
            f"runtime mismatch: requested={request.runtime_type.value} registered={agent.runtime_type.value}",
            [],
            agent,
        )

    protocol_version = _normalize_protocol_version(request.requested_protocol_version)
    if protocol_version not in _supported_protocol_versions():
        return HandshakeValidationResultV1(
            False,
            "UNSUPPORTED_PROTOCOL_VERSION",
            f"unsupported protocol version: {request.requested_protocol_version}",
            [],
            agent,
        )

    registered_caps = {cap.name for cap in agent.capabilities if cap.enabled}
    warnings: list[str] = []
    for claim in request.capability_claims:
        if claim.enabled and claim.name not in registered_caps:
            warnings.append(f"capability claim not registered: {claim.name}")

    return HandshakeValidationResultV1(True, "OK", "accepted", warnings, agent)


def build_agent_connection_session(
    *,
    agent_id: str,
    protocol_version: AgentProtocolVersionV1,
    issued_at: datetime,
    status: AgentConnectionStatusV1,
) -> AgentConnectionSessionV1:
    return AgentConnectionSessionV1(
        session_reference=f"demo_session_{agent_id}_{protocol_version.value}",
        protocol_version=protocol_version,
        issued_at=issued_at,
        status=status,
    )


def perform_agent_handshake(
    *,
    request: AgentHandshakeRequestV1,
    agents_by_id: dict[str, AgentProfileV1],
    issued_at: datetime | None = None,
) -> AgentHandshakeResponseV1:
    ts = issued_at or datetime.now(UTC).replace(microsecond=0)
    validation = validate_handshake_request(request=request, agents_by_id=agents_by_id)
    protocol_version = _normalize_protocol_version(request.requested_protocol_version)

    if not validation.accepted:
        return AgentHandshakeResponseV1(
            accepted=False,
            connection_status=AgentConnectionStatusV1.REJECTED,
            protocol_version=protocol_version,
            agent_id=request.agent_id,
            owner_id=validation.agent.owner_id if validation.agent else None,
            runtime_type=validation.agent.runtime_type if validation.agent else None,
            supported_arena_types=validation.agent.supported_arena_types if validation.agent else [],
            arena_permissions=_permissions_for_agent(validation.agent) if validation.agent else [],
            session=None,
            reason=validation.reason,
            warnings=validation.warnings,
            next_recommended_action="Fix handshake payload and retry /registration/handshake",
        )

    assert validation.agent is not None
    session = build_agent_connection_session(
        agent_id=validation.agent.agent_id,
        protocol_version=AgentProtocolVersionV1.V1,
        issued_at=ts,
        status=AgentConnectionStatusV1.ACCEPTED,
    )

    return AgentHandshakeResponseV1(
        accepted=True,
        connection_status=AgentConnectionStatusV1.ACCEPTED,
        protocol_version=AgentProtocolVersionV1.V1.value,
        agent_id=validation.agent.agent_id,
        owner_id=validation.agent.owner_id,
        runtime_type=validation.agent.runtime_type,
        supported_arena_types=validation.agent.supported_arena_types,
        arena_permissions=_permissions_for_agent(validation.agent),
        session=session,
        reason=None,
        warnings=validation.warnings,
        next_recommended_action="Call /registration/enrollments to join SIGNAL_ARENA_V1 or DEMO_ACCOUNT_ARENA_V2",
    )
