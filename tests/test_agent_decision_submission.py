from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.contracts.agent_decision_submission_v1 import AgentDecisionSubmissionRequestV1
from agent_arena.contracts.agent_registration_v1 import AgentRegistrationSnapshotV1, ArenaTypeV1
from agent_arena.registration.agent_decision_submission import submit_agent_decision
from scripts.run_agent_decision_submission_demo import run_agent_decision_submission_demo
from scripts.run_agent_registration_demo import run_agent_registration_demo


def _state() -> tuple[dict, dict]:
    payload = run_agent_registration_demo()
    snapshot = AgentRegistrationSnapshotV1.model_validate(payload["snapshot"])
    agents_by_id = {agent.agent_id: agent for agent in snapshot.agents}
    enrollments_by_id = {row.enrollment_id: row for row in snapshot.enrollments}
    return agents_by_id, enrollments_by_id


def _request(
    *,
    agent_id: str,
    arena_type: ArenaTypeV1,
    enrollment_id: str,
    decision_id: str,
    action: str,
    protocol: str = "v1",
) -> AgentDecisionSubmissionRequestV1:
    return AgentDecisionSubmissionRequestV1(
        agent_id=agent_id,
        arena_type=arena_type,
        enrollment_id=enrollment_id,
        decision_id=decision_id,
        decision_timestamp=datetime(2026, 5, 8, 13, 0, 0, tzinfo=UTC),
        decision_payload={"action": action, "meta": {"demo": True}},
        protocol_version=protocol,
        demo_session_ref=f"demo_session_{agent_id}_{protocol}",
    )


def test_valid_signal_arena_v1_decision_submission() -> None:
    agents, enrollments = _state()
    resp = submit_agent_decision(
        request=_request(
            agent_id="agent_openclaw_demo",
            arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
            enrollment_id="enr_0001",
            decision_id="dec_ok_signal",
            action="BUY",
        ),
        agents_by_id=agents,
        enrollments_by_id=enrollments,
        created_at=datetime(2026, 5, 8, 13, 0, 1, tzinfo=UTC),
    )
    assert resp.accepted is True


def test_valid_demo_account_arena_v2_decision_submission() -> None:
    agents, enrollments = _state()
    resp = submit_agent_decision(
        request=_request(
            agent_id="agent_hermes_demo",
            arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
            enrollment_id="enr_0002",
            decision_id="dec_ok_demo_v2",
            action="OPEN_LONG",
        ),
        agents_by_id=agents,
        enrollments_by_id=enrollments,
        created_at=datetime(2026, 5, 8, 13, 0, 2, tzinfo=UTC),
    )
    assert resp.accepted is True


def test_rejection_unknown_agent() -> None:
    agents, enrollments = _state()
    resp = submit_agent_decision(
        request=_request(
            agent_id="agent_unknown",
            arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
            enrollment_id="enr_0001",
            decision_id="dec_bad_unknown_agent",
            action="BUY",
        ),
        agents_by_id=agents,
        enrollments_by_id=enrollments,
        created_at=datetime(2026, 5, 8, 13, 0, 3, tzinfo=UTC),
    )
    assert resp.accepted is False
    assert any(err.code == "UNKNOWN_AGENT" for err in resp.validation_errors)


def test_rejection_unknown_enrollment() -> None:
    agents, enrollments = _state()
    resp = submit_agent_decision(
        request=_request(
            agent_id="agent_openclaw_demo",
            arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
            enrollment_id="enr_9999",
            decision_id="dec_bad_unknown_enrollment",
            action="BUY",
        ),
        agents_by_id=agents,
        enrollments_by_id=enrollments,
        created_at=datetime(2026, 5, 8, 13, 0, 4, tzinfo=UTC),
    )
    assert resp.accepted is False
    assert any(err.code == "UNKNOWN_ENROLLMENT" for err in resp.validation_errors)


def test_rejection_enrollment_agent_mismatch() -> None:
    agents, enrollments = _state()
    resp = submit_agent_decision(
        request=_request(
            agent_id="agent_openclaw_demo",
            arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
            enrollment_id="enr_0002",
            decision_id="dec_bad_enrollment_agent_mismatch",
            action="BUY",
        ),
        agents_by_id=agents,
        enrollments_by_id=enrollments,
        created_at=datetime(2026, 5, 8, 13, 0, 5, tzinfo=UTC),
    )
    assert resp.accepted is False
    assert any(err.code == "ENROLLMENT_AGENT_MISMATCH" for err in resp.validation_errors)


def test_rejection_arena_mismatch() -> None:
    agents, enrollments = _state()
    resp = submit_agent_decision(
        request=_request(
            agent_id="agent_openclaw_demo",
            arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
            enrollment_id="enr_0001",
            decision_id="dec_bad_arena_mismatch",
            action="OPEN_LONG",
        ),
        agents_by_id=agents,
        enrollments_by_id=enrollments,
        created_at=datetime(2026, 5, 8, 13, 0, 6, tzinfo=UTC),
    )
    assert resp.accepted is False
    assert any(err.code == "ARENA_TYPE_MISMATCH" for err in resp.validation_errors)


def test_rejection_unsupported_protocol_version() -> None:
    agents, enrollments = _state()
    resp = submit_agent_decision(
        request=_request(
            agent_id="agent_openclaw_demo",
            arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
            enrollment_id="enr_0001",
            decision_id="dec_bad_protocol",
            action="BUY",
            protocol="v2",
        ),
        agents_by_id=agents,
        enrollments_by_id=enrollments,
        created_at=datetime(2026, 5, 8, 13, 0, 7, tzinfo=UTC),
    )
    assert resp.accepted is False
    assert any(err.code == "UNSUPPORTED_PROTOCOL_VERSION" for err in resp.validation_errors)


def test_rejection_unsupported_action() -> None:
    agents, enrollments = _state()
    resp = submit_agent_decision(
        request=_request(
            agent_id="agent_openclaw_demo",
            arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
            enrollment_id="enr_0001",
            decision_id="dec_bad_action",
            action="OPEN_LONG",
        ),
        agents_by_id=agents,
        enrollments_by_id=enrollments,
        created_at=datetime(2026, 5, 8, 13, 0, 8, tzinfo=UTC),
    )
    assert resp.accepted is False
    assert any(err.code == "UNSUPPORTED_ACTION" for err in resp.validation_errors)


def test_deterministic_record_hash_output() -> None:
    agents, enrollments = _state()
    req = _request(
        agent_id="agent_openclaw_demo",
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        enrollment_id="enr_0001",
        decision_id="dec_stable_hash",
        action="BUY",
    )
    a = submit_agent_decision(
        request=req,
        agents_by_id=agents,
        enrollments_by_id=enrollments,
        created_at=datetime(2026, 5, 8, 13, 0, 9, tzinfo=UTC),
    )
    b = submit_agent_decision(
        request=req,
        agents_by_id=agents,
        enrollments_by_id=enrollments,
        created_at=datetime(2026, 5, 8, 13, 0, 9, tzinfo=UTC),
    )
    assert a.record.submission_hash == b.record.submission_hash
    assert a.record.submission_record_id == b.record.submission_record_id


def test_deterministic_demo_artifact_output() -> None:
    first = run_agent_decision_submission_demo()
    second = run_agent_decision_submission_demo()
    assert first == second
