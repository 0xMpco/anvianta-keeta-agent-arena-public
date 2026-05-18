from __future__ import annotations

import json
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.agent_performance_scorecard_v1 import (
    AgentPerformanceScorecardBuildResultV1,
    AgentPerformanceScorecardManifestV1,
    AgentPerformanceScorecardMetricsV1,
    AgentPerformanceScorecardV1,
)
from agent_arena.contracts.agent_performance_timeline_v1 import (
    AgentPerformanceTimelineEntryV1,
    AgentPerformanceTimelineV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_AGENT_PERFORMANCE_SCORECARDS_PATH = (
    ROOT / "artifacts" / "agent_performance_scorecard" / "agent_performance_scorecards.json"
)
DEFAULT_AGENT_PERFORMANCE_SCORECARD_MANIFEST_PATH = (
    ROOT / "artifacts" / "agent_performance_scorecard" / "agent_performance_scorecard_manifest.json"
)


def _round_metric(value: float) -> float:
    return round(value, 6)


def _scorecard_sort_key(scorecard: AgentPerformanceScorecardV1) -> tuple[str, str]:
    return (scorecard.agent_id, scorecard.scorecard_id)


def _decision_key(entry: AgentPerformanceTimelineEntryV1) -> str:
    if entry.intake_ledger_entry_hash:
        return f"intake:{entry.intake_ledger_entry_hash}"
    return f"decision:{entry.decision_id}"


def _proof_ready(
    *,
    total_decisions: int,
    execution_attempt_count: int,
    execution_success_rate: float,
    unsupported_or_unmatched_events: int,
) -> bool:
    return (
        total_decisions >= 5
        and execution_attempt_count >= 3
        and execution_success_rate >= 0.5
        and unsupported_or_unmatched_events == 0
    )


def build_agent_performance_scorecards(
    *,
    timeline: AgentPerformanceTimelineV1,
    generated_at: datetime | None = None,
) -> list[AgentPerformanceScorecardV1]:
    ts = (generated_at or timeline.generated_at).astimezone(UTC).replace(microsecond=0)

    by_agent: dict[str, list[AgentPerformanceTimelineEntryV1]] = defaultdict(list)
    for row in timeline.entries:
        by_agent[row.agent_id].append(row)

    scorecards: list[AgentPerformanceScorecardV1] = []
    for agent_id in sorted(by_agent.keys()):
        rows = by_agent[agent_id]

        decision_keys: set[str] = set()
        accepted_keys: set[str] = set()
        rejected_keys: set[str] = set()
        executed_local_simulations = 0
        execution_attempt_count = 0
        failed_or_rejected_executions = 0
        unsupported_or_unmatched_events = 0

        for row in rows:
            if row.event_type == "UNMATCHED_EXECUTION":
                unsupported_or_unmatched_events += 1
                continue

            key = _decision_key(row)
            decision_keys.add(key)
            if row.decision_status == "ACCEPTED":
                accepted_keys.add(key)
            if row.decision_status == "REJECTED":
                rejected_keys.add(key)

            if row.event_type == "EXECUTED":
                executed_local_simulations += 1
                execution_attempt_count += 1
            elif row.event_type == "EXECUTION_ATTEMPT":
                execution_attempt_count += 1
                failed_or_rejected_executions += 1

        total_decisions = len(decision_keys)
        accepted_decisions = len(accepted_keys)
        rejected_decisions = len(rejected_keys)

        activity_score = _round_metric(min(100.0, float(total_decisions * 10)))
        execution_success_rate = _round_metric(executed_local_simulations / max(1, execution_attempt_count))
        rejection_rate = _round_metric(rejected_decisions / max(1, total_decisions))

        unmatched_event_penalty = float(unsupported_or_unmatched_events * 10)
        reliability_score = _round_metric(max(0.0, 100.0 - (rejection_rate * 100.0) - unmatched_event_penalty))
        placeholder_performance_score = _round_metric((activity_score + reliability_score) / 2.0)

        metrics = AgentPerformanceScorecardMetricsV1(
            total_decisions=total_decisions,
            accepted_decisions=accepted_decisions,
            rejected_decisions=rejected_decisions,
            executed_local_simulations=executed_local_simulations,
            execution_attempt_count=execution_attempt_count,
            failed_or_rejected_executions=failed_or_rejected_executions,
            unsupported_or_unmatched_events=unsupported_or_unmatched_events,
            activity_score=activity_score,
            execution_success_rate=execution_success_rate,
            rejection_rate=rejection_rate,
            reliability_score=reliability_score,
            placeholder_performance_score=placeholder_performance_score,
            proof_readiness_flag=_proof_ready(
                total_decisions=total_decisions,
                execution_attempt_count=execution_attempt_count,
                execution_success_rate=execution_success_rate,
                unsupported_or_unmatched_events=unsupported_or_unmatched_events,
            ),
        )
        scorecards.append(
            AgentPerformanceScorecardV1(
                scorecard_id=f"scorecard_{agent_id}",
                generated_at=ts,
                agent_id=agent_id,
                source_timeline_hash=timeline.timeline_hash,
                metrics=metrics,
                metadata={
                    "score_formula_version": "agent_performance_scorecard_v1",
                    "unmatched_event_penalty_per_event": 10,
                },
            )
        )

    scorecards.sort(key=_scorecard_sort_key)
    return scorecards


def build_agent_performance_scorecard_manifest(
    *,
    timeline: AgentPerformanceTimelineV1,
    scorecards: list[AgentPerformanceScorecardV1],
    scorecards_hash: str,
    scorecards_path: Path = DEFAULT_AGENT_PERFORMANCE_SCORECARDS_PATH,
    generated_at: datetime | None = None,
) -> AgentPerformanceScorecardManifestV1:
    ts = (generated_at or timeline.generated_at).astimezone(UTC).replace(microsecond=0)
    payload = {
        "schema_version": "agent_arena.agent_performance_scorecard_manifest.v1",
        "scorecards_path": str(scorecards_path),
        "scorecard_count": len(scorecards),
        "agent_ids": [row.agent_id for row in scorecards],
        "source_timeline_hash": timeline.timeline_hash,
        "source_timeline_entry_count": len(timeline.entries),
        "scorecards_hash": scorecards_hash,
    }
    return AgentPerformanceScorecardManifestV1(
        generated_at=ts,
        scorecards_path=str(scorecards_path),
        scorecard_count=payload["scorecard_count"],
        agent_ids=payload["agent_ids"],
        source_timeline_hash=timeline.timeline_hash,
        source_timeline_entry_count=len(timeline.entries),
        scorecards_hash=scorecards_hash,
        manifest_hash=canonical_json_hash(payload),
    )


def export_agent_performance_scorecards(
    *,
    timeline: AgentPerformanceTimelineV1,
    scorecards_path: Path = DEFAULT_AGENT_PERFORMANCE_SCORECARDS_PATH,
    manifest_path: Path = DEFAULT_AGENT_PERFORMANCE_SCORECARD_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> AgentPerformanceScorecardBuildResultV1:
    ts = (generated_at or timeline.generated_at).astimezone(UTC).replace(microsecond=0)
    scorecards = build_agent_performance_scorecards(timeline=timeline, generated_at=ts)

    scorecards_hash = canonical_json_hash(
        {
            "scorecards": [row.model_dump(mode="json") for row in scorecards],
            "source_timeline_hash": timeline.timeline_hash,
        }
    )
    manifest = build_agent_performance_scorecard_manifest(
        timeline=timeline,
        scorecards=scorecards,
        scorecards_hash=scorecards_hash,
        scorecards_path=scorecards_path,
        generated_at=ts,
    )

    payload = AgentPerformanceScorecardBuildResultV1(
        generated_at=ts,
        source_timeline_hash=timeline.timeline_hash,
        scorecards_hash=scorecards_hash,
        scorecards=scorecards,
        manifest=manifest,
    )

    scorecards_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    scorecards_path.write_text(json.dumps(payload.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return payload
