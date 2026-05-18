from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.agent_decision_submission_v1 import AgentDecisionSubmissionRequestV1
from agent_arena.contracts.agent_registration_v1 import AgentRegistrationSnapshotV1, ArenaTypeV1
from agent_arena.contracts.decision_execution_router_v1 import (
    DecisionExecutionModeV1,
    DecisionExecutionRouteRequestV1,
    DecisionExecutionRouteStatusV1,
)
from agent_arena.registration.agent_decision_submission import submit_agent_decision
from agent_arena.registration.decision_execution_router import route_decision_submission_record
from scripts.run_agent_registration_demo import run_agent_registration_demo
from scripts.run_decision_execution_router_demo import run_decision_execution_router_demo


def _state() -> tuple[dict, dict]:
    payload = run_agent_registration_demo()
    snapshot = AgentRegistrationSnapshotV1.model_validate(payload["snapshot"])
    agents_by_id = {agent.agent_id: agent for agent in snapshot.agents}
    enrollments_by_id = {row.enrollment_id: row for row in snapshot.enrollments}
    return agents_by_id, enrollments_by_id


def _submit(
    *,
    agent_id: str,
    arena_type: ArenaTypeV1,
    enrollment_id: str,
    decision_id: str,
    action: str,
    created_at: datetime,
):
    agents_by_id, enrollments_by_id = _state()
    request = AgentDecisionSubmissionRequestV1(
        agent_id=agent_id,
        arena_type=arena_type,
        enrollment_id=enrollment_id,
        decision_id=decision_id,
        decision_timestamp=created_at,
        decision_payload={"action": action},
        protocol_version="v1",
        demo_session_ref=f"demo_session_{agent_id}_v1",
    )
    return submit_agent_decision(
        request=request,
        agents_by_id=agents_by_id,
        enrollments_by_id=enrollments_by_id,
        created_at=created_at,
    )


def _route_request(*, record, mode: DecisionExecutionModeV1 = DecisionExecutionModeV1.DRY_RUN) -> DecisionExecutionRouteRequestV1:
    return DecisionExecutionRouteRequestV1(
        submission_record=record,
        mode=mode,
        requested_at=datetime(2026, 5, 8, 16, 0, 0, tzinfo=UTC),
        metadata={"test": True},
    )


def test_accepted_signal_arena_v1_decision_is_routable() -> None:
    accepted = _submit(
        agent_id="agent_openclaw_demo",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        enrollment_id="enr_0001",
        decision_id="router_test_signal_001",
        action="BUY",
        created_at=datetime(2026, 5, 8, 16, 0, 1, tzinfo=UTC),
    )
    result = route_decision_submission_record(request=_route_request(record=accepted.record))
    assert result.route_status == DecisionExecutionRouteStatusV1.ROUTABLE
    assert result.routable is True
    assert result.target is not None
    assert result.target.arena_type == ArenaTypeV1.SIGNAL_ARENA_V1


def test_accepted_demo_account_arena_v2_decision_is_routable() -> None:
    accepted = _submit(
        agent_id="agent_hermes_demo",
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        enrollment_id="enr_0002",
        decision_id="router_test_demo_v2_001",
        action="OPEN_LONG",
        created_at=datetime(2026, 5, 8, 16, 0, 2, tzinfo=UTC),
    )
    result = route_decision_submission_record(request=_route_request(record=accepted.record))
    assert result.route_status == DecisionExecutionRouteStatusV1.ROUTABLE
    assert result.routable is True
    assert result.target is not None
    assert result.target.arena_type == ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2


def test_rejected_intake_is_not_routable() -> None:
    rejected = _submit(
        agent_id="agent_openclaw_demo",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        enrollment_id="enr_0001",
        decision_id="router_test_rejected_001",
        action="OPEN_LONG",
        created_at=datetime(2026, 5, 8, 16, 0, 3, tzinfo=UTC),
    )
    result = route_decision_submission_record(request=_route_request(record=rejected.record))
    assert result.route_status == DecisionExecutionRouteStatusV1.REJECTED_INTAKE
    assert result.routable is False


def test_unsupported_action_is_not_routable() -> None:
    accepted = _submit(
        agent_id="agent_openclaw_demo",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        enrollment_id="enr_0001",
        decision_id="router_test_unsupported_action_001",
        action="BUY",
        created_at=datetime(2026, 5, 8, 16, 0, 4, tzinfo=UTC),
    )
    bad_record = accepted.record.model_copy(
        update={"payload_summary": accepted.record.payload_summary.model_copy(update={"action": "NOT_A_REAL_ACTION"})}
    )
    result = route_decision_submission_record(request=_route_request(record=bad_record))
    assert result.route_status == DecisionExecutionRouteStatusV1.UNSUPPORTED_ACTION
    assert result.routable is False


def test_unsupported_arena_is_not_routable() -> None:
    accepted = _submit(
        agent_id="agent_openclaw_demo",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        enrollment_id="enr_0001",
        decision_id="router_test_unsupported_arena_001",
        action="BUY",
        created_at=datetime(2026, 5, 8, 16, 0, 5, tzinfo=UTC),
    )
    bad_record = accepted.record.model_copy(update={"arena_type": "UNSUPPORTED_ARENA_V9"})
    result = route_decision_submission_record(request=_route_request(record=bad_record))
    assert result.route_status == DecisionExecutionRouteStatusV1.UNSUPPORTED_ARENA
    assert result.routable is False


def test_disabled_mode_returns_execution_disabled() -> None:
    accepted = _submit(
        agent_id="agent_openclaw_demo",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        enrollment_id="enr_0001",
        decision_id="router_test_disabled_001",
        action="HOLD",
        created_at=datetime(2026, 5, 8, 16, 0, 6, tzinfo=UTC),
    )
    result = route_decision_submission_record(request=_route_request(record=accepted.record, mode=DecisionExecutionModeV1.DISABLED))
    assert result.route_status == DecisionExecutionRouteStatusV1.EXECUTION_DISABLED
    assert result.routable is False
    assert result.dry_run_plan is None


def test_dry_run_plan_contains_no_mutation_flag() -> None:
    accepted = _submit(
        agent_id="agent_openclaw_demo",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        enrollment_id="enr_0001",
        decision_id="router_test_plan_001",
        action="HOLD",
        created_at=datetime(2026, 5, 8, 16, 0, 7, tzinfo=UTC),
    )
    result = route_decision_submission_record(request=_route_request(record=accepted.record))
    assert result.dry_run_plan is not None
    assert result.dry_run_plan.mutation_allowed is False
    assert result.dry_run_plan.no_arena_state_mutation is True
    assert result.dry_run_plan.no_balance_mutation is True


def test_route_result_hash_deterministic() -> None:
    accepted = _submit(
        agent_id="agent_openclaw_demo",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        enrollment_id="enr_0001",
        decision_id="router_test_hash_001",
        action="BUY",
        created_at=datetime(2026, 5, 8, 16, 0, 8, tzinfo=UTC),
    )
    request = _route_request(record=accepted.record)
    a = route_decision_submission_record(request=request)
    b = route_decision_submission_record(request=request)
    assert a.route_result_hash == b.route_result_hash


def test_demo_artifact_deterministic(tmp_path: Path) -> None:
    out_path = tmp_path / "router_demo.json"
    manifest_path = tmp_path / "router_manifest.json"
    first = run_decision_execution_router_demo(output_path=out_path, manifest_path=manifest_path)
    second = run_decision_execution_router_demo(output_path=out_path, manifest_path=manifest_path)
    assert first == second
