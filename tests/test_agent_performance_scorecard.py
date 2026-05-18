from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.agent_performance_timeline_v1 import (
    AgentPerformanceTimelineEntryV1,
    AgentPerformanceTimelineV1,
)
from agent_arena.dashboard.agent_performance_scorecard import (
    build_agent_performance_scorecard_manifest,
    build_agent_performance_scorecards,
    export_agent_performance_scorecards,
)


def _entry(
    *,
    sequence_number: int,
    agent_id: str,
    enrollment_id: str,
    decision_id: str,
    decision_status: str,
    event_type: str,
    execution_status: str | None,
    intake_hash: str | None,
    execution_hash: str | None,
) -> AgentPerformanceTimelineEntryV1:
    return AgentPerformanceTimelineEntryV1(
        timeline_entry_id=f"timeline_{sequence_number:06d}",
        sequence_number=sequence_number,
        agent_id=agent_id,
        enrollment_id=enrollment_id,
        arena_type="SIGNAL_ARENA_V1",
        decision_id=decision_id,
        decision_status=decision_status,
        execution_status=execution_status,
        submission_record_hash=f"submission_hash_{sequence_number}",
        execution_result_hash=f"execution_result_hash_{sequence_number}" if execution_hash else None,
        intake_ledger_entry_hash=intake_hash,
        execution_ledger_entry_hash=execution_hash,
        created_at=datetime(2026, 5, 8, 22, 30, sequence_number, tzinfo=UTC),
        event_type=event_type,  # type: ignore[arg-type]
        metadata={},
    )


def _timeline() -> AgentPerformanceTimelineV1:
    entries = [
        _entry(
            sequence_number=1,
            agent_id="agent_alpha",
            enrollment_id="enroll_alpha",
            decision_id="decision_1",
            decision_status="ACCEPTED",
            event_type="DECISION_ONLY",
            execution_status=None,
            intake_hash="intake_hash_1",
            execution_hash=None,
        ),
        _entry(
            sequence_number=2,
            agent_id="agent_alpha",
            enrollment_id="enroll_alpha",
            decision_id="decision_2",
            decision_status="ACCEPTED",
            event_type="EXECUTED",
            execution_status="EXECUTED_LOCAL_SIMULATION",
            intake_hash="intake_hash_2",
            execution_hash="exec_hash_2",
        ),
        _entry(
            sequence_number=3,
            agent_id="agent_alpha",
            enrollment_id="enroll_alpha",
            decision_id="decision_3",
            decision_status="REJECTED",
            event_type="REJECTED",
            execution_status=None,
            intake_hash="intake_hash_3",
            execution_hash=None,
        ),
        _entry(
            sequence_number=4,
            agent_id="agent_alpha",
            enrollment_id="enroll_alpha",
            decision_id="decision_4",
            decision_status="ACCEPTED",
            event_type="EXECUTION_ATTEMPT",
            execution_status="REJECTED",
            intake_hash="intake_hash_4",
            execution_hash="exec_hash_4",
        ),
        _entry(
            sequence_number=5,
            agent_id="agent_bravo",
            enrollment_id="enroll_bravo",
            decision_id="decision_unmatched",
            decision_status="UNKNOWN_FROM_INTAKE",
            event_type="UNMATCHED_EXECUTION",
            execution_status="EXECUTED_LOCAL_SIMULATION",
            intake_hash=None,
            execution_hash="exec_hash_5",
        ),
    ]
    return AgentPerformanceTimelineV1(
        generated_at=datetime(2026, 5, 8, 22, 31, 0, tzinfo=UTC),
        timeline_hash="sha256:timeline_hash_for_scorecard_tests",
        entries=entries,
        per_agent_summaries=[],
        warnings=["Unmatched execution row"],
        metadata={"source": "unit_test"},
    )


def test_scorecard_groups_entries_by_agent_id() -> None:
    timeline = _timeline()
    scorecards = build_agent_performance_scorecards(timeline=timeline)
    assert [row.agent_id for row in scorecards] == ["agent_alpha", "agent_bravo"]


def test_scorecard_total_accepted_rejected_counts_are_correct() -> None:
    timeline = _timeline()
    scorecards = build_agent_performance_scorecards(timeline=timeline)
    alpha = next(row for row in scorecards if row.agent_id == "agent_alpha")
    assert alpha.metrics.total_decisions == 4
    assert alpha.metrics.accepted_decisions == 3
    assert alpha.metrics.rejected_decisions == 1


def test_execution_success_rate_is_deterministic() -> None:
    timeline = _timeline()
    a = build_agent_performance_scorecards(timeline=timeline)
    b = build_agent_performance_scorecards(timeline=timeline)
    alpha_a = next(row for row in a if row.agent_id == "agent_alpha")
    alpha_b = next(row for row in b if row.agent_id == "agent_alpha")
    assert alpha_a.metrics.execution_success_rate == 0.5
    assert alpha_a.metrics.execution_success_rate == alpha_b.metrics.execution_success_rate


def test_reliability_score_is_deterministic() -> None:
    timeline = _timeline()
    a = build_agent_performance_scorecards(timeline=timeline)
    b = build_agent_performance_scorecards(timeline=timeline)
    alpha_a = next(row for row in a if row.agent_id == "agent_alpha")
    alpha_b = next(row for row in b if row.agent_id == "agent_alpha")
    assert alpha_a.metrics.reliability_score == 75.0
    assert alpha_a.metrics.reliability_score == alpha_b.metrics.reliability_score


def test_placeholder_performance_score_is_deterministic() -> None:
    timeline = _timeline()
    scorecards = build_agent_performance_scorecards(timeline=timeline)
    alpha = next(row for row in scorecards if row.agent_id == "agent_alpha")
    assert alpha.metrics.placeholder_performance_score == 57.5


def test_manifest_hash_is_deterministic(tmp_path: Path) -> None:
    timeline = _timeline()
    built = export_agent_performance_scorecards(
        timeline=timeline,
        scorecards_path=tmp_path / "scorecards.json",
        manifest_path=tmp_path / "scorecards_manifest.json",
        generated_at=datetime(2026, 5, 8, 22, 32, 0, tzinfo=UTC),
    )
    a = build_agent_performance_scorecard_manifest(
        timeline=timeline,
        scorecards=built.scorecards,
        scorecards_hash=built.scorecards_hash,
        scorecards_path=tmp_path / "scorecards.json",
        generated_at=datetime(2026, 5, 8, 22, 32, 0, tzinfo=UTC),
    )
    b = build_agent_performance_scorecard_manifest(
        timeline=timeline,
        scorecards=built.scorecards,
        scorecards_hash=built.scorecards_hash,
        scorecards_path=tmp_path / "scorecards.json",
        generated_at=datetime(2026, 5, 8, 22, 32, 0, tzinfo=UTC),
    )
    assert a.manifest_hash == b.manifest_hash
