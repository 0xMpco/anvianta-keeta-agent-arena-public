from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.agent_decision_submission_v1 import (
    AgentDecisionSubmissionRecordV1,
    AgentDecisionSubmissionStatusV1,
)
from agent_arena.contracts.agent_registration_v1 import ArenaTypeV1
from agent_arena.contracts.decision_execution_router_v1 import (
    DecisionExecutionDryRunPlanV1,
    DecisionExecutionModeV1,
    DecisionExecutionRouteRequestV1,
    DecisionExecutionRouteResultV1,
    DecisionExecutionRouteStatusV1,
    DecisionExecutionRouterManifestV1,
    DecisionExecutionTargetV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.registration.agent_decision_submission import (
    DEMO_ACCOUNT_ARENA_V2_ALLOWED_ACTIONS,
    SIGNAL_ARENA_V1_ALLOWED_ACTIONS,
)
from agent_arena.sdk.signing import decision_payload_hash


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DECISION_EXECUTION_ROUTER_DEMO_PATH = ROOT / "artifacts" / "decision_execution_router" / "decision_execution_router_demo.json"
DEFAULT_DECISION_EXECUTION_ROUTER_MANIFEST_PATH = (
    ROOT / "artifacts" / "decision_execution_router" / "decision_execution_router_manifest.json"
)

_TARGET_BY_ARENA: dict[str, DecisionExecutionTargetV1] = {
    ArenaTypeV1.SIGNAL_ARENA_V1.value: DecisionExecutionTargetV1(
        arena_type=ArenaTypeV1.SIGNAL_ARENA_V1,
        target_id="signal_arena_v1_router_target",
        execution_interface="SIGNAL_ARENA_V1_DRY_RUN_INTERFACE",
        supports_execution=False,
        mutation_allowed=False,
    ),
    ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2.value: DecisionExecutionTargetV1(
        arena_type=ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2,
        target_id="demo_account_arena_v2_router_target",
        execution_interface="DEMO_ACCOUNT_ARENA_V2_DRY_RUN_INTERFACE",
        supports_execution=False,
        mutation_allowed=False,
    ),
}

_ALLOWED_ACTIONS_BY_ARENA: dict[str, set[str]] = {
    ArenaTypeV1.SIGNAL_ARENA_V1.value: SIGNAL_ARENA_V1_ALLOWED_ACTIONS,
    ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2.value: DEMO_ACCOUNT_ARENA_V2_ALLOWED_ACTIONS,
}


def _hash_payload(payload: dict[str, Any]) -> str:
    return decision_payload_hash(payload)


def _action_of(record: AgentDecisionSubmissionRecordV1) -> str:
    return str(record.payload_summary.action or "").strip()


def _route_result_hash(result: DecisionExecutionRouteResultV1) -> str:
    payload = result.model_dump(mode="json", exclude={"route_result_hash"})
    return _hash_payload(payload)


def build_dry_run_execution_plan(
    *,
    request: DecisionExecutionRouteRequestV1,
    target: DecisionExecutionTargetV1,
    action: str,
) -> DecisionExecutionDryRunPlanV1:
    plan_payload = {
        "schema_version": "agent_arena.decision_execution_dry_run_plan.v1",
        "submission_record_id": request.submission_record.submission_record_id,
        "submission_hash": request.submission_record.submission_hash,
        "decision_id": request.submission_record.decision_id,
        "arena_type": target.arena_type.value,
        "action": action,
        "requested_at": request.requested_at.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    }
    digest = _hash_payload(plan_payload).split(":", 1)[1]
    plan_id = f"execution_dry_run_{digest[:16]}"
    plan_hash = _hash_payload(
        {
            **plan_payload,
            "plan_id": plan_id,
            "mode": "DRY_RUN",
            "mutation_allowed": False,
            "no_arena_state_mutation": True,
            "no_balance_mutation": True,
            "no_keeta_call": True,
        }
    )
    return DecisionExecutionDryRunPlanV1(
        plan_id=plan_id,
        would_execute=True,
        mutation_allowed=False,
        no_arena_state_mutation=True,
        no_balance_mutation=True,
        no_keeta_call=True,
        planned_target=target,
        planned_action=action,
        notes="Dry-run routing plan only. No execution and no state mutation performed.",
        plan_hash=plan_hash,
        metadata={
            "intake_schema": request.submission_record.schema_version,
            "mode_guardrail": "DRY_RUN_ONLY",
        },
    )


def route_decision_submission_record(
    *,
    request: DecisionExecutionRouteRequestV1,
) -> DecisionExecutionRouteResultV1:
    record = request.submission_record
    arena_value = record.arena_type.value if isinstance(record.arena_type, ArenaTypeV1) else str(record.arena_type)
    action = _action_of(record)

    status = DecisionExecutionRouteStatusV1.NOT_ROUTABLE
    reason = "Decision is not routable."
    target: DecisionExecutionTargetV1 | None = None
    dry_run_plan: DecisionExecutionDryRunPlanV1 | None = None
    routable = False

    if request.mode == DecisionExecutionModeV1.DISABLED:
        status = DecisionExecutionRouteStatusV1.EXECUTION_DISABLED
        reason = "Execution router is disabled. No routing plan produced."
    elif record.status != AgentDecisionSubmissionStatusV1.ACCEPTED:
        status = DecisionExecutionRouteStatusV1.REJECTED_INTAKE
        reason = "Intake record is rejected; only accepted records are routable."
    elif arena_value not in _TARGET_BY_ARENA:
        status = DecisionExecutionRouteStatusV1.UNSUPPORTED_ARENA
        reason = f"Unsupported arena for routing: {arena_value}"
    else:
        allowed_actions = _ALLOWED_ACTIONS_BY_ARENA.get(arena_value, set())
        if action not in allowed_actions:
            status = DecisionExecutionRouteStatusV1.UNSUPPORTED_ACTION
            reason = f"Unsupported action for {arena_value}: {action}"
        else:
            status = DecisionExecutionRouteStatusV1.ROUTABLE
            reason = "Decision is routable to local dry-run target."
            target = _TARGET_BY_ARENA[arena_value]
            routable = True
            if request.mode == DecisionExecutionModeV1.DRY_RUN:
                dry_run_plan = build_dry_run_execution_plan(request=request, target=target, action=action)
            elif request.mode == DecisionExecutionModeV1.FUTURE_EXECUTION_PLACEHOLDER:
                reason = "Decision is routable. Future execution mode placeholder active."

    result = DecisionExecutionRouteResultV1(
        mode=request.mode,
        route_status=status,
        routable=routable,
        submission_record_id=record.submission_record_id,
        submission_hash=record.submission_hash,
        decision_id=record.decision_id,
        agent_id=record.agent_id,
        enrollment_id=record.enrollment_id,
        arena_type=arena_value,
        action=action,
        target=target,
        dry_run_plan=dry_run_plan,
        reason=reason,
        requested_at=request.requested_at.astimezone(UTC).replace(microsecond=0),
        metadata=dict(sorted((request.metadata or {}).items())),
        route_result_hash="sha256:placeholder",
    )
    return result.model_copy(update={"route_result_hash": _route_result_hash(result)})


def build_execution_router_manifest(
    *,
    results: list[DecisionExecutionRouteResultV1],
    mode: DecisionExecutionModeV1 = DecisionExecutionModeV1.DRY_RUN,
    generated_at: datetime | None = None,
    manifest_path: Path = DEFAULT_DECISION_EXECUTION_ROUTER_MANIFEST_PATH,
    metadata: dict[str, Any] | None = None,
) -> DecisionExecutionRouterManifestV1:
    ts = (generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    status_counts = Counter([row.route_status.value for row in results])
    route_result_hashes = [row.route_result_hash for row in results]

    manifest_payload = {
        "schema_version": "agent_arena.decision_execution_router_manifest.v1",
        "mode": mode.value,
        "total_records": len(results),
        "routable_count": len([row for row in results if row.routable]),
        "non_routable_count": len([row for row in results if not row.routable]),
        "status_counts": dict(sorted(status_counts.items())),
        "route_result_hashes": route_result_hashes,
        "dry_run_only": mode == DecisionExecutionModeV1.DRY_RUN,
        "metadata": dict(sorted((metadata or {}).items())),
    }
    manifest_hash = canonical_json_hash(manifest_payload)

    manifest = DecisionExecutionRouterManifestV1(
        generated_at=ts,
        mode=mode,
        total_records=manifest_payload["total_records"],
        routable_count=manifest_payload["routable_count"],
        non_routable_count=manifest_payload["non_routable_count"],
        status_counts=manifest_payload["status_counts"],
        route_result_hashes=route_result_hashes,
        dry_run_only=manifest_payload["dry_run_only"],
        manifest_hash=manifest_hash,
        metadata=manifest_payload["metadata"],
    )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return manifest
