from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from agent_arena.contracts.agent_decision_submission_v1 import AgentDecisionSubmissionRequestV1
from agent_arena.contracts.agent_registration_v1 import AgentRegistrationSnapshotV1, ArenaTypeV1
from agent_arena.contracts.demo_account_execution_adapter_v1 import DemoAccountExecutionModeV1, DemoAccountExecutionRequestV1
from agent_arena.contracts.demo_account_v1 import DemoAccountRiskConfigV1
from agent_arena.contracts.decision_execution_router_v1 import DecisionExecutionModeV1, DecisionExecutionRouteRequestV1
from agent_arena.paper.demo_account_arena_v2 import DemoAccountArenaV2Engine
from agent_arena.paper.demo_account_execution_adapter import execute_demo_account_decision_local_simulation
from agent_arena.registration.agent_decision_submission import submit_agent_decision
from agent_arena.registration.decision_execution_router import route_decision_submission_record
from scripts.run_agent_registration_demo import run_agent_registration_demo
from scripts.run_demo_account_execution_adapter_demo import run_demo_account_execution_adapter_demo


def _risk() -> DemoAccountRiskConfigV1:
    return DemoAccountRiskConfigV1(
        initial_balance=Decimal("10000"),
        fee_bps=0.0,
        slippage_bps=0.0,
        max_exposure_notional=Decimal("100000"),
        max_drawdown_pct=0.5,
        allowed_markets=["BTCUSDT"],
        episode_start=datetime(2026, 5, 8, 0, 0, 0, tzinfo=UTC),
        episode_end=datetime(2026, 12, 31, 23, 59, 59, tzinfo=UTC),
        allow_negative_cash=False,
        max_actions_per_episode=10000,
    )


def _engine() -> DemoAccountArenaV2Engine:
    return DemoAccountArenaV2Engine(
        risk_config_by_agent={
            "agent_hermes_demo": _risk(),
            "agent_openclaw_demo": _risk(),
        }
    )


def _state() -> tuple[dict, dict]:
    payload = run_agent_registration_demo()
    snapshot = AgentRegistrationSnapshotV1.model_validate(payload["snapshot"])
    agents_by_id = {agent.agent_id: agent for agent in snapshot.agents}
    enrollments_by_id = {row.enrollment_id: row for row in snapshot.enrollments}
    return agents_by_id, enrollments_by_id


def _submitted_record(*, agent_id: str, arena_type: ArenaTypeV1, enrollment_id: str, decision_id: str, action: str):
    agents_by_id, enrollments_by_id = _state()
    req = AgentDecisionSubmissionRequestV1(
        agent_id=agent_id,
        arena_type=arena_type,
        enrollment_id=enrollment_id,
        decision_id=decision_id,
        decision_timestamp=datetime(2026, 5, 8, 10, 0, 0, tzinfo=UTC),
        decision_payload={"action": action},
        protocol_version="v1",
        demo_session_ref="demo_exec_adapter_test",
    )
    submission = submit_agent_decision(
        request=req,
        agents_by_id=agents_by_id,
        enrollments_by_id=enrollments_by_id,
        created_at=datetime(2026, 5, 8, 10, 0, 1, tzinfo=UTC),
    )
    return submission.record


def _route(record):
    return route_decision_submission_record(
        request=DecisionExecutionRouteRequestV1(
            submission_record=record,
            mode=DecisionExecutionModeV1.DRY_RUN,
            requested_at=datetime(2026, 5, 8, 10, 0, 2, tzinfo=UTC),
            metadata={"test": True},
        )
    )


def _exec_request(*, record, route_result, mode: DemoAccountExecutionModeV1, payload: dict):
    return DemoAccountExecutionRequestV1(
        mode=mode,
        submission_record=record,
        route_result=route_result,
        execution_payload=payload,
        market_prices={"BTCUSDT": "100"},
        requested_at=datetime(2026, 5, 8, 10, 0, 3, tzinfo=UTC),
        metadata={"test": True},
    )


def test_dry_run_only_does_not_mutate_demo_account() -> None:
    engine = _engine()
    record = _submitted_record(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="exec_test_dry_run_001",
        action="HOLD",
    )
    route_result = _route(record)
    before = engine.accounts["agent_hermes_demo"].model_dump(mode="json")
    result = execute_demo_account_decision_local_simulation(
        request=_exec_request(record=record, route_result=route_result, mode=DemoAccountExecutionModeV1.DRY_RUN_ONLY, payload={"action": "HOLD", "market": "BTCUSDT"}),
        engine=engine,
    )
    after = engine.accounts["agent_hermes_demo"].model_dump(mode="json")
    assert result.status.value == "DRY_RUN_ONLY"
    assert before == after


def test_disabled_does_not_mutate_demo_account() -> None:
    engine = _engine()
    record = _submitted_record(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="exec_test_disabled_001",
        action="HOLD",
    )
    route_result = _route(record)
    before = engine.accounts["agent_hermes_demo"].model_dump(mode="json")
    result = execute_demo_account_decision_local_simulation(
        request=_exec_request(record=record, route_result=route_result, mode=DemoAccountExecutionModeV1.DISABLED, payload={"action": "HOLD", "market": "BTCUSDT"}),
        engine=engine,
    )
    after = engine.accounts["agent_hermes_demo"].model_dump(mode="json")
    assert result.status.value == "EXECUTION_DISABLED"
    assert before == after


def test_local_simulation_open_long_mutates_account() -> None:
    engine = _engine()
    record = _submitted_record(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="exec_test_open_001",
        action="OPEN_LONG",
    )
    route_result = _route(record)
    result = execute_demo_account_decision_local_simulation(
        request=_exec_request(
            record=record,
            route_result=route_result,
            mode=DemoAccountExecutionModeV1.LOCAL_SIMULATION,
            payload={"action": "OPEN_LONG", "quantity": "10", "market": "BTCUSDT"},
        ),
        engine=engine,
    )
    assert result.status.value == "EXECUTED_LOCAL_SIMULATION"
    assert result.after_account_snapshot is not None
    assert result.after_account_snapshot["positions"]["BTCUSDT"]["quantity"] == "10"


def test_local_simulation_increase_mutates_account() -> None:
    engine = _engine()
    open_record = _submitted_record(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="exec_test_increase_open_001",
        action="OPEN_LONG",
    )
    execute_demo_account_decision_local_simulation(
        request=_exec_request(
            record=open_record,
            route_result=_route(open_record),
            mode=DemoAccountExecutionModeV1.LOCAL_SIMULATION,
            payload={"action": "OPEN_LONG", "quantity": "10", "market": "BTCUSDT"},
        ),
        engine=engine,
    )
    inc_record = _submitted_record(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="exec_test_increase_001",
        action="INCREASE",
    )
    result = execute_demo_account_decision_local_simulation(
        request=_exec_request(
            record=inc_record,
            route_result=_route(inc_record),
            mode=DemoAccountExecutionModeV1.LOCAL_SIMULATION,
            payload={"action": "INCREASE", "quantity": "5", "market": "BTCUSDT"},
        ),
        engine=engine,
    )
    assert result.after_account_snapshot is not None
    assert result.after_account_snapshot["positions"]["BTCUSDT"]["quantity"] == "15"


def test_local_simulation_reduce_mutates_account() -> None:
    engine = _engine()
    open_record = _submitted_record(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="exec_test_reduce_open_001",
        action="OPEN_LONG",
    )
    execute_demo_account_decision_local_simulation(
        request=_exec_request(
            record=open_record,
            route_result=_route(open_record),
            mode=DemoAccountExecutionModeV1.LOCAL_SIMULATION,
            payload={"action": "OPEN_LONG", "quantity": "10", "market": "BTCUSDT"},
        ),
        engine=engine,
    )
    reduce_record = _submitted_record(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="exec_test_reduce_001",
        action="REDUCE",
    )
    result = execute_demo_account_decision_local_simulation(
        request=_exec_request(
            record=reduce_record,
            route_result=_route(reduce_record),
            mode=DemoAccountExecutionModeV1.LOCAL_SIMULATION,
            payload={"action": "REDUCE", "quantity": "3", "market": "BTCUSDT"},
        ),
        engine=engine,
    )
    assert result.after_account_snapshot is not None
    assert result.after_account_snapshot["positions"]["BTCUSDT"]["quantity"] == "7"


def test_local_simulation_close_mutates_account() -> None:
    engine = _engine()
    open_record = _submitted_record(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="exec_test_close_open_001",
        action="OPEN_LONG",
    )
    execute_demo_account_decision_local_simulation(
        request=_exec_request(
            record=open_record,
            route_result=_route(open_record),
            mode=DemoAccountExecutionModeV1.LOCAL_SIMULATION,
            payload={"action": "OPEN_LONG", "quantity": "10", "market": "BTCUSDT"},
        ),
        engine=engine,
    )
    close_record = _submitted_record(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="exec_test_close_001",
        action="CLOSE",
    )
    result = execute_demo_account_decision_local_simulation(
        request=_exec_request(
            record=close_record,
            route_result=_route(close_record),
            mode=DemoAccountExecutionModeV1.LOCAL_SIMULATION,
            payload={"action": "CLOSE", "market": "BTCUSDT"},
        ),
        engine=engine,
    )
    assert result.after_account_snapshot is not None
    assert result.after_account_snapshot["positions"] == {}


def test_unsupported_signal_arena_decision_rejected() -> None:
    engine = _engine()
    signal_record = _submitted_record(
        agent_id="agent_openclaw_demo",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        enrollment_id="enr_0001",
        decision_id="exec_test_signal_001",
        action="BUY",
    )
    result = execute_demo_account_decision_local_simulation(
        request=_exec_request(
            record=signal_record,
            route_result=_route(signal_record),
            mode=DemoAccountExecutionModeV1.LOCAL_SIMULATION,
            payload={"action": "BUY", "market": "BTCUSDT"},
        ),
        engine=engine,
    )
    assert result.status.value == "REJECTED"
    assert "DEMO_ACCOUNT_ARENA_V2" in result.reason


def test_rejected_intake_record_rejected() -> None:
    engine = _engine()
    rejected_record = _submitted_record(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="exec_test_rejected_intake_001",
        action="BUY",
    )
    result = execute_demo_account_decision_local_simulation(
        request=_exec_request(
            record=rejected_record,
            route_result=_route(rejected_record),
            mode=DemoAccountExecutionModeV1.LOCAL_SIMULATION,
            payload={"action": "BUY", "market": "BTCUSDT"},
        ),
        engine=engine,
    )
    assert result.status.value == "REJECTED"
    assert "ACCEPTED" in result.reason


def test_unroutable_route_rejected() -> None:
    engine = _engine()
    record = _submitted_record(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="exec_test_unroutable_001",
        action="HOLD",
    )
    bad_record = record.model_copy(update={"payload_summary": record.payload_summary.model_copy(update={"action": "PANIC"})})
    unroutable_route = _route(bad_record)
    result = execute_demo_account_decision_local_simulation(
        request=_exec_request(
            record=record,
            route_result=unroutable_route,
            mode=DemoAccountExecutionModeV1.LOCAL_SIMULATION,
            payload={"action": "HOLD", "market": "BTCUSDT"},
        ),
        engine=engine,
    )
    assert result.status.value == "REJECTED"
    assert "ROUTABLE" in result.reason


def test_deterministic_execution_result_hash() -> None:
    engine_a = _engine()
    engine_b = _engine()
    record = _submitted_record(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="exec_test_hash_001",
        action="HOLD",
    )
    route = _route(record)
    req = _exec_request(
        record=record,
        route_result=route,
        mode=DemoAccountExecutionModeV1.DRY_RUN_ONLY,
        payload={"action": "HOLD", "market": "BTCUSDT"},
    )
    a = execute_demo_account_decision_local_simulation(request=req, engine=engine_a)
    b = execute_demo_account_decision_local_simulation(request=req, engine=engine_b)
    assert a.execution_result_hash == b.execution_result_hash


def test_demo_artifact_deterministic(tmp_path: Path) -> None:
    output_path = tmp_path / "demo_account_execution_adapter_demo.json"
    manifest_path = tmp_path / "demo_account_execution_adapter_manifest.json"
    first = run_demo_account_execution_adapter_demo(output_path=output_path, manifest_path=manifest_path)
    second = run_demo_account_execution_adapter_demo(output_path=output_path, manifest_path=manifest_path)
    assert first == second
