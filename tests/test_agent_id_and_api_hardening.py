from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from agent_arena.api.app import app
from agent_arena.api.demo_tournament_routes import reset_demo_tournament_store
from agent_arena.contracts.agent_registration_v1 import (
    AgentConnectionConfigV1,
    AgentProfileV1,
    AgentRuntimeTypeV1,
    ArenaTypeV1,
    HumanOwnerV1,
)
from agent_arena.external_agent_sdk.client import ArenaClient
from agent_arena.registration.agent_registration import AgentRegistrationService
from agent_arena.security.agent_id import validate_agent_id


@pytest.fixture(autouse=True)
def _reset_store() -> None:
    reset_demo_tournament_store()
    yield
    reset_demo_tournament_store()


client = TestClient(app)


@pytest.mark.parametrize("value", ["agent_ok", "AGENT-1", "a1_b2-c3"])
def test_agent_id_accepts_valid_values(value: str) -> None:
    assert validate_agent_id(value) == value


@pytest.mark.parametrize(
    "value",
    ["../evil", "agent/evil", "agent.evil", "agent evil", "ag", "a" * 65, "agent_á"],
)
def test_agent_id_rejects_unsafe_values(value: str) -> None:
    with pytest.raises(ValueError):
        validate_agent_id(value)


def test_external_register_rejects_unsafe_agent_id() -> None:
    resp = client.post(
        "/external/agents/register",
        json={"agent_id": "../evil", "display_name": "Bad"},
    )
    assert resp.status_code == 400
    assert "must match" in resp.json()["detail"]


def test_external_decision_rejects_unsafe_agent_id() -> None:
    resp = client.post(
        "/external/decisions",
        json={"agent_id": "agent.evil", "action": "BUY_YES", "confidence": 0.5},
    )
    assert resp.status_code == 200
    assert resp.json()["accepted"] is False
    assert "must match" in resp.json()["rejection_reason"]


def test_registration_service_rejects_invalid_agent_id() -> None:
    service = AgentRegistrationService(
        owners=[
            HumanOwnerV1(
                owner_id="owner_1",
                display_name="Owner",
                created_at=datetime.now(UTC),
            )
        ]
    )
    good_agent = AgentProfileV1(
        agent_id="agent_good",
        owner_id="owner_1",
        display_name="Good",
        runtime_type=AgentRuntimeTypeV1.CUSTOM_API,
        supported_arena_types=[ArenaTypeV1.SIGNAL_ARENA_V1],
        connection_config=AgentConnectionConfigV1(),
        created_at=datetime.now(UTC),
    )
    service.add_agent(good_agent)
    out = service.validate_enrollment_request(
        owner_id="owner_1",
        agent_id="agent.bad",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
    )
    assert out.accepted is False
    assert out.code == "INVALID_AGENT_ID"


def test_external_sdk_rejects_unsafe_agent_id_filename_usage(tmp_path) -> None:
    sdk = ArenaClient()
    with pytest.raises(ValueError):
        sdk.build_agent_manifest(
            agent_id="agent evil",
            agent_name="Bad",
            author_name="X",
            strategy_type="test",
        )
