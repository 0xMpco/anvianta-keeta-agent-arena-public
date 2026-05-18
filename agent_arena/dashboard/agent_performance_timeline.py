from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.agent_performance_timeline_v1 import (
    AgentPerformanceTimelineBuildResultV1,
    AgentPerformanceTimelineEntryV1,
    AgentPerformanceTimelineManifestV1,
    AgentPerformanceTimelineSummaryV1,
    AgentPerformanceTimelineV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.paper.demo_account_execution_ledger import (
    DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
    read_demo_account_execution_ledger,
)
from agent_arena.registration.decision_intake_ledger import (
    DEFAULT_DECISION_INTAKE_LEDGER_PATH,
    read_decision_intake_ledger,
)
from agent_arena.sdk.signing import decision_payload_hash


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_AGENT_PERFORMANCE_TIMELINE_PATH = (
    ROOT / "artifacts" / "agent_performance_timeline" / "agent_performance_timeline.json"
)
DEFAULT_AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH = (
    ROOT / "artifacts" / "agent_performance_timeline" / "agent_performance_timeline_manifest.json"
)


def _hash(payload: dict[str, Any]) -> str:
    return decision_payload_hash(payload)


def _event_type(decision_status: str, execution_status: str | None, matched_execution: bool, unmatched_execution: bool) -> str:
    if unmatched_execution:
        return "UNMATCHED_EXECUTION"
    if decision_status == "REJECTED":
        return "REJECTED"
    if matched_execution and execution_status == "EXECUTED_LOCAL_SIMULATION":
        return "EXECUTED"
    if matched_execution:
        return "EXECUTION_ATTEMPT"
    return "DECISION_ONLY"


def _sort_key(entry: AgentPerformanceTimelineEntryV1) -> tuple:
    return (
        entry.agent_id,
        entry.enrollment_id,
        entry.decision_id,
        entry.created_at.isoformat(),
        entry.event_type,
        str(entry.intake_ledger_entry_hash or ""),
        str(entry.execution_ledger_entry_hash or ""),
    )


def build_agent_performance_timeline(
    *,
    decision_intake_ledger_path: Path = DEFAULT_DECISION_INTAKE_LEDGER_PATH,
    demo_account_execution_ledger_path: Path = DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
    generated_at: datetime | None = None,
) -> AgentPerformanceTimelineV1:
    intake_rows = read_decision_intake_ledger(ledger_path=decision_intake_ledger_path)
    execution_rows = read_demo_account_execution_ledger(ledger_path=demo_account_execution_ledger_path)

    execution_by_key: dict[tuple[str, str, str], list[Any]] = {}
    for row in execution_rows:
        key = (row.agent_id, row.enrollment_id, row.decision_id)
        execution_by_key.setdefault(key, []).append(row)
    for key in execution_by_key:
        execution_by_key[key].sort(key=lambda item: (item.sequence_number, item.created_at.isoformat(), item.entry_hash))

    entries: list[AgentPerformanceTimelineEntryV1] = []
    warnings: list[str] = []
    matched_execution_hashes: set[str] = set()

    for intake in intake_rows:
        key = (intake.agent_id, intake.enrollment_id, intake.decision_id)
        matched = execution_by_key.get(key, [])
        if not matched:
            entry = AgentPerformanceTimelineEntryV1(
                timeline_entry_id=f"timeline_{intake.sequence_number:06d}_{intake.entry_hash.split(':',1)[1][:10]}",
                sequence_number=1,
                agent_id=intake.agent_id,
                enrollment_id=intake.enrollment_id,
                arena_type=intake.arena_type.value,
                decision_id=intake.decision_id,
                decision_status=intake.submission_status.value,
                execution_status=None,
                submission_record_hash=intake.submission_record_hash,
                execution_result_hash=None,
                intake_ledger_entry_hash=intake.entry_hash,
                execution_ledger_entry_hash=None,
                created_at=intake.created_at,
                event_type=_event_type(intake.submission_status.value, None, False, False),
                metadata={"intake_sequence_number": intake.sequence_number},
            )
            entries.append(entry)
            continue

        for matched_row in matched:
            matched_execution_hashes.add(matched_row.entry_hash)
            entry = AgentPerformanceTimelineEntryV1(
                timeline_entry_id=f"timeline_{intake.sequence_number:06d}_{matched_row.sequence_number:06d}",
                sequence_number=1,
                agent_id=intake.agent_id,
                enrollment_id=intake.enrollment_id,
                arena_type=intake.arena_type.value,
                decision_id=intake.decision_id,
                decision_status=intake.submission_status.value,
                execution_status=matched_row.execution_status,
                submission_record_hash=intake.submission_record_hash,
                execution_result_hash=matched_row.execution_result_hash,
                intake_ledger_entry_hash=intake.entry_hash,
                execution_ledger_entry_hash=matched_row.entry_hash,
                created_at=max(intake.created_at, matched_row.created_at),
                event_type=_event_type(intake.submission_status.value, matched_row.execution_status, True, False),
                metadata={
                    "intake_sequence_number": intake.sequence_number,
                    "execution_sequence_number": matched_row.sequence_number,
                    "before_snapshot_hash": matched_row.before_snapshot_hash,
                    "after_snapshot_hash": matched_row.after_snapshot_hash,
                },
            )
            entries.append(entry)

    for execution in execution_rows:
        if execution.entry_hash in matched_execution_hashes:
            continue
        warning = (
            f"Unmatched execution ledger entry for {execution.agent_id}/{execution.enrollment_id}/{execution.decision_id} "
            f"(execution_sequence={execution.sequence_number})"
        )
        warnings.append(warning)
        entry = AgentPerformanceTimelineEntryV1(
            timeline_entry_id=f"timeline_unmatched_{execution.sequence_number:06d}",
            sequence_number=1,
            agent_id=execution.agent_id,
            enrollment_id=execution.enrollment_id,
            arena_type=execution.arena_type,
            decision_id=execution.decision_id,
            decision_status="UNKNOWN_FROM_INTAKE",
            execution_status=execution.execution_status,
            submission_record_hash=None,
            execution_result_hash=execution.execution_result_hash,
            intake_ledger_entry_hash=None,
            execution_ledger_entry_hash=execution.entry_hash,
            created_at=execution.created_at,
            event_type=_event_type("UNKNOWN_FROM_INTAKE", execution.execution_status, False, True),
            metadata={
                "execution_sequence_number": execution.sequence_number,
                "before_snapshot_hash": execution.before_snapshot_hash,
                "after_snapshot_hash": execution.after_snapshot_hash,
                "warning": warning,
            },
        )
        entries.append(entry)

    entries.sort(key=_sort_key)
    for idx, row in enumerate(entries, start=1):
        row.sequence_number = idx

    by_agent: dict[str, list[AgentPerformanceTimelineEntryV1]] = {}
    for row in entries:
        by_agent.setdefault(row.agent_id, []).append(row)

    summaries: list[AgentPerformanceTimelineSummaryV1] = []
    for agent_id in sorted(by_agent.keys()):
        rows = by_agent[agent_id]
        total_decisions = len([r for r in rows if r.event_type != "UNMATCHED_EXECUTION"])
        accepted = len([r for r in rows if r.decision_status == "ACCEPTED"])
        rejected = len([r for r in rows if r.decision_status == "REJECTED"])
        executed = len([r for r in rows if r.event_type == "EXECUTED"])
        attempts = len([r for r in rows if r.event_type in {"EXECUTION_ATTEMPT", "EXECUTED"}])
        unmatched = len([r for r in rows if r.event_type == "UNMATCHED_EXECUTION"])
        summaries.append(
            AgentPerformanceTimelineSummaryV1(
                agent_id=agent_id,
                total_decisions=total_decisions,
                accepted_decisions=accepted,
                rejected_decisions=rejected,
                executed_count=executed,
                execution_attempts=attempts,
                unmatched_executions=unmatched,
                routed_placeholders=max(accepted - attempts, 0),
                performance_placeholder={
                    "win_rate_placeholder": None,
                    "pnl_placeholder": None,
                    "consistency_placeholder": None,
                },
            )
        )

    ts = (generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    timeline_payload = {
        "entries": [row.model_dump(mode="json") for row in entries],
        "summaries": [row.model_dump(mode="json") for row in summaries],
        "warnings": warnings,
    }
    timeline_hash = canonical_json_hash(timeline_payload)
    return AgentPerformanceTimelineV1(
        generated_at=ts,
        timeline_hash=timeline_hash,
        entries=entries,
        per_agent_summaries=summaries,
        warnings=warnings,
        metadata={
            "decision_intake_ledger_path": str(decision_intake_ledger_path),
            "demo_account_execution_ledger_path": str(demo_account_execution_ledger_path),
        },
    )


def build_agent_performance_timeline_manifest(
    *,
    timeline: AgentPerformanceTimelineV1,
    timeline_path: Path = DEFAULT_AGENT_PERFORMANCE_TIMELINE_PATH,
    generated_at: datetime | None = None,
) -> AgentPerformanceTimelineManifestV1:
    ts = (generated_at or timeline.generated_at).astimezone(UTC).replace(microsecond=0)
    event_counts = Counter([row.event_type for row in timeline.entries])
    payload = {
        "schema_version": "agent_arena.agent_performance_timeline_manifest.v1",
        "timeline_path": str(timeline_path),
        "entry_count": len(timeline.entries),
        "agent_count": len(timeline.per_agent_summaries),
        "event_type_counts": dict(sorted(event_counts.items())),
        "warning_count": len(timeline.warnings),
        "timeline_hash": timeline.timeline_hash,
    }
    return AgentPerformanceTimelineManifestV1(
        generated_at=ts,
        timeline_path=str(timeline_path),
        entry_count=payload["entry_count"],
        agent_count=payload["agent_count"],
        event_type_counts=payload["event_type_counts"],
        warning_count=payload["warning_count"],
        timeline_hash=timeline.timeline_hash,
        manifest_hash=canonical_json_hash(payload),
    )


def export_agent_performance_timeline(
    *,
    decision_intake_ledger_path: Path = DEFAULT_DECISION_INTAKE_LEDGER_PATH,
    demo_account_execution_ledger_path: Path = DEFAULT_DEMO_ACCOUNT_EXECUTION_LEDGER_PATH,
    timeline_path: Path = DEFAULT_AGENT_PERFORMANCE_TIMELINE_PATH,
    manifest_path: Path = DEFAULT_AGENT_PERFORMANCE_TIMELINE_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> AgentPerformanceTimelineBuildResultV1:
    timeline = build_agent_performance_timeline(
        decision_intake_ledger_path=decision_intake_ledger_path,
        demo_account_execution_ledger_path=demo_account_execution_ledger_path,
        generated_at=generated_at,
    )
    manifest = build_agent_performance_timeline_manifest(
        timeline=timeline,
        timeline_path=timeline_path,
        generated_at=generated_at,
    )
    timeline_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    timeline_path.write_text(json.dumps(timeline.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return AgentPerformanceTimelineBuildResultV1(timeline=timeline, manifest=manifest)
