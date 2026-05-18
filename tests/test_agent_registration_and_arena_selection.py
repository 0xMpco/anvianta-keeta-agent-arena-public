from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from agent_arena.contracts.agent_registration_v1 import (
    AgentCapabilityV1,
    AgentConnectionConfigV1,
    AgentProfileV1,
    AgentRuntimeTypeV1,
    ArenaTypeV1,
    EnrollmentStatusV1,
    HumanOwnerV1,
)
from agent_arena.kernel.paper_round import run_paper_round
from agent_arena.paper.execution import PaperExecutionConfig
from agent_arena.registration.agent_registration import AgentRegistrationService
from agent_arena.storage.jsonl_store import append_jsonl
from scripts.run_agent_registration_demo import run_agent_registration_demo
from scripts.run_demo_account_arena_v2 import run_demo_account_arena_v2


FIXTURE_CONTEXTS = Path(__file__).resolve().parent / "fixtures" / "market_context_fixture_v1.jsonl"


def _ts(minute: int) -> datetime:
    return datetime(2026, 5, 7, 14, 0, 0, tzinfo=UTC) + timedelta(minutes=minute)


def _owner() -> HumanOwnerV1:
    return HumanOwnerV1(
        owner_id="owner_test",
        display_name="Owner Test",
        team_name="Test Team",
        created_at=_ts(0),
        metadata={"demo": True},
    )


def _agent(*, arenas: list[ArenaTypeV1], runtime: AgentRuntimeTypeV1 = AgentRuntimeTypeV1.PYTHON_SDK) -> AgentProfileV1:
    return AgentProfileV1(
        agent_id="agent_test",
        owner_id="owner_test",
        display_name="Agent Test",
        runtime_type=runtime,
        supported_arena_types=arenas,
        capabilities=[AgentCapabilityV1(name="LONG_SHORT", enabled=True, description="Directional support")],
        connection_config=AgentConnectionConfigV1(
            sdk_client_name="test-sdk",
            callback_mode="POLL",
            api_key_hash="demo_hash_value",
            notes="demo only",
        ),
        created_at=_ts(1),
        status=EnrollmentStatusV1.CREATED,
        metadata={"demo": True},
    )


def test_valid_owner_creation() -> None:
    owner = _owner()
    assert owner.owner_id == "owner_test"
    assert owner.status == "ACTIVE"


def test_valid_agent_profile_creation() -> None:
    agent = _agent(arenas=[ArenaTypeV1.SIGNAL_ARENA_V1])
    assert agent.agent_id == "agent_test"
    assert agent.runtime_type == AgentRuntimeTypeV1.PYTHON_SDK
    assert agent.supported_arena_types == [ArenaTypeV1.SIGNAL_ARENA_V1]


def test_valid_enrollment_into_signal_arena_v1() -> None:
    svc = AgentRegistrationService(owners=[_owner()], agents=[_agent(arenas=[ArenaTypeV1.SIGNAL_ARENA_V1])])
    enr = svc.request_enrollment(
        owner_id="owner_test",
        agent_id="agent_test",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        ts=_ts(2),
    )
    assert enr.status == EnrollmentStatusV1.CREATED


def test_valid_enrollment_into_demo_account_arena_v2() -> None:
    svc = AgentRegistrationService(owners=[_owner()], agents=[_agent(arenas=[ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2])])
    enr = svc.request_enrollment(
        owner_id="owner_test",
        agent_id="agent_test",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        ts=_ts(2),
    )
    assert enr.status == EnrollmentStatusV1.CREATED


def test_rejection_when_arena_not_supported() -> None:
    svc = AgentRegistrationService(owners=[_owner()], agents=[_agent(arenas=[ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2])])
    enr = svc.request_enrollment(
        owner_id="owner_test",
        agent_id="agent_test",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        ts=_ts(3),
    )
    assert enr.status == EnrollmentStatusV1.REJECTED
    assert enr.rejection_code == "ARENA_NOT_SUPPORTED"


def test_rejection_unknown_runtime_type() -> None:
    owner = _owner()
    base = _agent(arenas=[ArenaTypeV1.SIGNAL_ARENA_V1])
    tampered = AgentProfileV1.model_construct(
        schema_version=base.schema_version,
        agent_id="agent_bad_runtime",
        owner_id=base.owner_id,
        display_name=base.display_name,
        runtime_type="UNSUPPORTED",
        supported_arena_types=base.supported_arena_types,
        capabilities=base.capabilities,
        connection_config=base.connection_config,
        created_at=base.created_at,
        status=base.status,
        metadata=base.metadata,
    )
    svc = AgentRegistrationService(owners=[owner], agents=[tampered])
    enr = svc.request_enrollment(
        owner_id="owner_test",
        agent_id="agent_bad_runtime",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        ts=_ts(4),
    )
    assert enr.status == EnrollmentStatusV1.REJECTED
    assert enr.rejection_code == "UNKNOWN_RUNTIME_TYPE"


def test_valid_lifecycle_transition() -> None:
    svc = AgentRegistrationService(owners=[_owner()], agents=[_agent(arenas=[ArenaTypeV1.SIGNAL_ARENA_V1])])
    enr = svc.request_enrollment(
        owner_id="owner_test",
        agent_id="agent_test",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        ts=_ts(5),
    )
    t1 = svc.transition_enrollment(enrollment_id=enr.enrollment_id, target_status=EnrollmentStatusV1.CONNECTED, ts=_ts(6))
    assert t1.accepted is True
    assert t1.enrollment.status == EnrollmentStatusV1.CONNECTED


def test_invalid_lifecycle_transition_rejected() -> None:
    svc = AgentRegistrationService(owners=[_owner()], agents=[_agent(arenas=[ArenaTypeV1.SIGNAL_ARENA_V1])])
    enr = svc.request_enrollment(
        owner_id="owner_test",
        agent_id="agent_test",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        ts=_ts(5),
    )
    t = svc.transition_enrollment(enrollment_id=enr.enrollment_id, target_status=EnrollmentStatusV1.COMPLETED, ts=_ts(6))
    assert t.accepted is False
    assert t.code == "INVALID_STATUS_TRANSITION"


def test_deterministic_demo_artifact_output() -> None:
    first = run_agent_registration_demo()
    second = run_agent_registration_demo()
    assert first == second


def _context_ids() -> list[str]:
    rows = [json.loads(line) for line in FIXTURE_CONTEXTS.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [str(row["context_id"]) for row in rows]


def test_existing_signal_v1_and_demo_v2_smoke() -> None:
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as td:
        decisions = Path(td) / "decisions_compat.jsonl"
        ids = _context_ids()
        append_jsonl(
            decisions,
            {
                "record_version": "agent_arena.decision_record.v1",
                "ingested_at": "2026-05-07T00:00:00Z",
                "decision": {
                    "schema_version": "agent_arena.agent_decision.v1",
                    "agent_id": "compat_agent",
                    "context_id": ids[0],
                    "action": "LONG",
                    "confidence": 0.8,
                    "target_exposure": 0.2,
                    "reasoning": "compat check",
                    "feature_refs_used": ["canonical_trend_label"],
                    "created_at": "2026-05-07T00:00:00Z",
                    "payload_hash": "compat_hash_v1_v2",
                    "sdk_version": "test",
                },
            },
        )
        out = run_paper_round(
            context_fixture_path=FIXTURE_CONTEXTS,
            decisions_path=decisions,
            config=PaperExecutionConfig(fee_bps=0.0, slippage_bps=0.0),
        )
    assert len(out.orders) == 1

    demo_v2_payload = run_demo_account_arena_v2()
    assert demo_v2_payload["mode"] == "DEMO_ACCOUNT_ARENA_V2"
