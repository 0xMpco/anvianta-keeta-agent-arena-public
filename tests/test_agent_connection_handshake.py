from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.contracts.agent_connection_v1 import AgentHandshakeRequestV1
from agent_arena.contracts.agent_registration_v1 import (
    AgentRegistrationSnapshotV1,
    AgentRuntimeTypeV1,
)
from agent_arena.registration.agent_connection import perform_agent_handshake
from scripts.run_agent_connection_handshake_demo import run_agent_connection_handshake_demo
from scripts.run_agent_registration_demo import run_agent_registration_demo


def _agents() -> dict:
    payload = run_agent_registration_demo()
    snapshot = AgentRegistrationSnapshotV1.model_validate(payload["snapshot"])
    return {agent.agent_id: agent for agent in snapshot.agents}


def _req(*, agent_id: str, runtime: AgentRuntimeTypeV1, protocol: str = "v1", claims: list[dict] | None = None) -> AgentHandshakeRequestV1:
    return AgentHandshakeRequestV1(
        agent_id=agent_id,
        runtime_type=runtime,
        sdk_client_name="test-client",
        requested_protocol_version=protocol,
        capability_claims=claims or [],
        callback_mode="POLL",
    )


def test_successful_openclaw_handshake() -> None:
    resp = perform_agent_handshake(
        request=_req(agent_id="agent_openclaw_demo", runtime=AgentRuntimeTypeV1.OPENCLAW),
        agents_by_id=_agents(),
        issued_at=datetime(2026, 5, 8, 10, 0, 0, tzinfo=UTC),
    )
    assert resp.accepted is True
    assert resp.agent_id == "agent_openclaw_demo"


def test_successful_hermes_handshake() -> None:
    resp = perform_agent_handshake(
        request=_req(agent_id="agent_hermes_demo", runtime=AgentRuntimeTypeV1.HERMES),
        agents_by_id=_agents(),
        issued_at=datetime(2026, 5, 8, 10, 0, 1, tzinfo=UTC),
    )
    assert resp.accepted is True
    assert resp.agent_id == "agent_hermes_demo"


def test_successful_custom_api_handshake() -> None:
    resp = perform_agent_handshake(
        request=_req(agent_id="agent_custom_api_demo", runtime=AgentRuntimeTypeV1.CUSTOM_API),
        agents_by_id=_agents(),
        issued_at=datetime(2026, 5, 8, 10, 0, 2, tzinfo=UTC),
    )
    assert resp.accepted is True
    assert resp.agent_id == "agent_custom_api_demo"


def test_rejection_unknown_agent_id() -> None:
    resp = perform_agent_handshake(
        request=_req(agent_id="agent_unknown_demo", runtime=AgentRuntimeTypeV1.OTHER),
        agents_by_id=_agents(),
        issued_at=datetime(2026, 5, 8, 10, 0, 3, tzinfo=UTC),
    )
    assert resp.accepted is False
    assert "not registered" in (resp.reason or "")


def test_rejection_runtime_mismatch() -> None:
    resp = perform_agent_handshake(
        request=_req(agent_id="agent_openclaw_demo", runtime=AgentRuntimeTypeV1.HERMES),
        agents_by_id=_agents(),
        issued_at=datetime(2026, 5, 8, 10, 0, 4, tzinfo=UTC),
    )
    assert resp.accepted is False
    assert "runtime mismatch" in (resp.reason or "")


def test_rejection_unsupported_protocol_version() -> None:
    resp = perform_agent_handshake(
        request=_req(agent_id="agent_openclaw_demo", runtime=AgentRuntimeTypeV1.OPENCLAW, protocol="v2"),
        agents_by_id=_agents(),
        issued_at=datetime(2026, 5, 8, 10, 0, 5, tzinfo=UTC),
    )
    assert resp.accepted is False
    assert "unsupported protocol version" in (resp.reason or "")


def test_warning_for_overclaimed_capabilities() -> None:
    resp = perform_agent_handshake(
        request=_req(
            agent_id="agent_custom_api_demo",
            runtime=AgentRuntimeTypeV1.CUSTOM_API,
            claims=[{"name": "WEBHOOK", "enabled": True}, {"name": "OVERCLAIMED", "enabled": True}],
        ),
        agents_by_id=_agents(),
        issued_at=datetime(2026, 5, 8, 10, 0, 6, tzinfo=UTC),
    )
    assert resp.accepted is True
    assert any("OVERCLAIMED" in item for item in resp.warnings)


def test_allowed_arena_action_permissions_returned() -> None:
    resp = perform_agent_handshake(
        request=_req(agent_id="agent_openclaw_demo", runtime=AgentRuntimeTypeV1.OPENCLAW),
        agents_by_id=_agents(),
        issued_at=datetime(2026, 5, 8, 10, 0, 7, tzinfo=UTC),
    )
    assert resp.accepted is True
    by_arena = {row.arena_type.value: row.allowed_actions for row in resp.arena_permissions}
    assert "SIGNAL_ARENA_V1" in by_arena
    assert "DEMO_ACCOUNT_ARENA_V2" in by_arena
    assert by_arena["SIGNAL_ARENA_V1"] == ["LONG", "SHORT", "CLOSE", "NO_TRADE"]
    assert by_arena["DEMO_ACCOUNT_ARENA_V2"] == [
        "OPEN_LONG",
        "OPEN_SHORT",
        "INCREASE",
        "REDUCE",
        "CLOSE",
        "HOLD",
        "SET_STOP_LOSS",
        "SET_TAKE_PROFIT",
    ]


def test_deterministic_demo_artifact_output() -> None:
    first = run_agent_connection_handshake_demo()
    second = run_agent_connection_handshake_demo()
    assert first == second
