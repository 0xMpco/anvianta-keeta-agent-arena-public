from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from agent_arena.contracts.agent_decision_submission_v1 import AgentDecisionSubmissionStatusV1
from agent_arena.contracts.agent_registration_v1 import ArenaTypeV1
from agent_arena.contracts.demo_account_execution_adapter_v1 import (
    DemoAccountExecutionAdapterManifestV1,
    DemoAccountExecutionModeV1,
    DemoAccountExecutionMutationSummaryV1,
    DemoAccountExecutionRequestV1,
    DemoAccountExecutionResultV1,
    DemoAccountExecutionStatusV1,
)
from agent_arena.contracts.demo_account_v1 import DemoAccountActionV1
from agent_arena.contracts.decision_execution_router_v1 import (
    DecisionExecutionModeV1,
    DecisionExecutionRouteStatusV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.paper.demo_account_arena_v2 import DemoAccountArenaV2Engine
from agent_arena.sdk.signing import decision_payload_hash


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DEMO_ACCOUNT_EXECUTION_ADAPTER_DEMO_PATH = (
    ROOT / "artifacts" / "demo_account_execution_adapter" / "demo_account_execution_adapter_demo.json"
)
DEFAULT_DEMO_ACCOUNT_EXECUTION_ADAPTER_MANIFEST_PATH = (
    ROOT / "artifacts" / "demo_account_execution_adapter" / "demo_account_execution_adapter_manifest.json"
)


def _hash_payload(payload: dict[str, Any]) -> str:
    return decision_payload_hash(payload)


def _to_decimal(value: str | float | int | Decimal) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _build_rejected_result(
    *,
    request: DemoAccountExecutionRequestV1,
    reason: str,
    status: DemoAccountExecutionStatusV1 = DemoAccountExecutionStatusV1.REJECTED,
    mutation_summary: DemoAccountExecutionMutationSummaryV1 | None = None,
) -> DemoAccountExecutionResultV1:
    summary = mutation_summary or DemoAccountExecutionMutationSummaryV1(
        mutated=False,
        local_simulation_only=True,
        engine_invoked=False,
        notes="Request rejected before invoking demo account engine.",
    )
    result = DemoAccountExecutionResultV1(
        mode=request.mode,
        status=status,
        accepted=False,
        agent_id=request.submission_record.agent_id,
        decision_id=request.submission_record.decision_id,
        submission_record_id=request.submission_record.submission_record_id,
        route_result_hash=request.route_result.route_result_hash,
        reason=reason,
        action=str(request.execution_payload.get("action") or request.submission_record.payload_summary.action or ""),
        market=str(request.execution_payload.get("market") or ""),
        mutation_summary=summary,
        before_account_snapshot=None,
        after_account_snapshot=None,
        engine_fill=None,
        engine_snapshot=None,
        requested_at=request.requested_at.astimezone(UTC).replace(microsecond=0),
        metadata=dict(sorted((request.metadata or {}).items())),
        execution_result_hash="sha256:placeholder",
    )
    return result.model_copy(update={"execution_result_hash": _execution_result_hash(result)})


def _execution_result_hash(result: DemoAccountExecutionResultV1) -> str:
    payload = result.model_dump(mode="json", exclude={"execution_result_hash"})
    return _hash_payload(payload)


def validate_demo_account_execution_request(*, request: DemoAccountExecutionRequestV1) -> tuple[bool, str]:
    if request.submission_record.arena_type != ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2:
        return False, "Only DEMO_ACCOUNT_ARENA_V2 submission records are supported."
    if request.submission_record.status != AgentDecisionSubmissionStatusV1.ACCEPTED:
        return False, "Submission record must be ACCEPTED."
    if request.route_result.mode != DecisionExecutionModeV1.DRY_RUN:
        return False, "Route result must come from DRY_RUN mode."
    if request.route_result.route_status != DecisionExecutionRouteStatusV1.ROUTABLE or not request.route_result.routable:
        return False, "Route result must be ROUTABLE."
    if request.route_result.arena_type != ArenaTypeV1.DEMO_ACCOUNT_ARENA_V2.value:
        return False, "Route result must target DEMO_ACCOUNT_ARENA_V2."
    payload_action = str(request.execution_payload.get("action") or "").strip()
    record_action = str(request.submission_record.payload_summary.action or "").strip()
    if not payload_action:
        return False, "execution_payload.action is required for simulation."
    if payload_action != record_action:
        return False, "execution_payload.action must match submission record action."
    if payload_action in {"OPEN_LONG", "OPEN_SHORT", "INCREASE", "REDUCE"} and request.execution_payload.get("quantity") is None:
        return False, f"execution_payload.quantity is required for action {payload_action}."
    market = str(request.execution_payload.get("market") or "").strip()
    if not market:
        return False, "execution_payload.market is required for simulation."
    if market not in request.market_prices:
        return False, "market_prices must include execution_payload.market."
    return True, "OK"


def execute_demo_account_decision_local_simulation(
    *,
    request: DemoAccountExecutionRequestV1,
    engine: DemoAccountArenaV2Engine,
) -> DemoAccountExecutionResultV1:
    if request.mode == DemoAccountExecutionModeV1.DISABLED:
        return _build_rejected_result(
            request=request,
            status=DemoAccountExecutionStatusV1.EXECUTION_DISABLED,
            reason="Demo account execution adapter is disabled.",
            mutation_summary=DemoAccountExecutionMutationSummaryV1(
                mutated=False,
                local_simulation_only=True,
                engine_invoked=False,
                notes="Execution disabled by request mode.",
            ),
        )

    ok, reason = validate_demo_account_execution_request(request=request)
    if not ok:
        return _build_rejected_result(request=request, reason=reason)

    if request.mode == DemoAccountExecutionModeV1.DRY_RUN_ONLY:
        dry_run = DemoAccountExecutionResultV1(
            mode=request.mode,
            status=DemoAccountExecutionStatusV1.DRY_RUN_ONLY,
            accepted=True,
            agent_id=request.submission_record.agent_id,
            decision_id=request.submission_record.decision_id,
            submission_record_id=request.submission_record.submission_record_id,
            route_result_hash=request.route_result.route_result_hash,
            reason="Dry-run-only mode: validated execution path without mutation.",
            action=str(request.execution_payload.get("action") or ""),
            market=str(request.execution_payload.get("market") or ""),
            mutation_summary=DemoAccountExecutionMutationSummaryV1(
                mutated=False,
                local_simulation_only=True,
                engine_invoked=False,
                notes="No mutation performed in DRY_RUN_ONLY mode.",
            ),
            before_account_snapshot=None,
            after_account_snapshot=None,
            engine_fill=None,
            engine_snapshot=None,
            requested_at=request.requested_at.astimezone(UTC).replace(microsecond=0),
            metadata=dict(sorted((request.metadata or {}).items())),
            execution_result_hash="sha256:placeholder",
        )
        return dry_run.model_copy(update={"execution_result_hash": _execution_result_hash(dry_run)})

    agent_id = request.submission_record.agent_id
    account = engine.accounts.get(agent_id)
    before_account_snapshot = account.model_dump(mode="json") if account is not None else None

    action = DemoAccountActionV1(
        action_id=f"demo_exec_{request.submission_record.submission_record_id}",
        agent_id=agent_id,
        market=str(request.execution_payload.get("market") or ""),
        action=str(request.execution_payload.get("action") or ""),
        quantity=(
            _to_decimal(request.execution_payload["quantity"])
            if request.execution_payload.get("quantity") is not None
            else None
        ),
        stop_loss_price=(
            _to_decimal(request.execution_payload["stop_loss_price"])
            if request.execution_payload.get("stop_loss_price") is not None
            else None
        ),
        take_profit_price=(
            _to_decimal(request.execution_payload["take_profit_price"])
            if request.execution_payload.get("take_profit_price") is not None
            else None
        ),
        submitted_at=request.requested_at.astimezone(UTC).replace(microsecond=0),
    )
    market_prices = {market: _to_decimal(value) for market, value in sorted(request.market_prices.items())}
    outcome = engine.process_action(action=action, market_prices=market_prices)
    account_after = engine.accounts.get(agent_id)
    after_account_snapshot = account_after.model_dump(mode="json") if account_after is not None else None

    result = DemoAccountExecutionResultV1(
        mode=request.mode,
        status=DemoAccountExecutionStatusV1.EXECUTED_LOCAL_SIMULATION,
        accepted=True,
        agent_id=agent_id,
        decision_id=request.submission_record.decision_id,
        submission_record_id=request.submission_record.submission_record_id,
        route_result_hash=request.route_result.route_result_hash,
        reason="Executed through Demo Account Arena v2 local simulation.",
        action=action.action,
        market=action.market,
        mutation_summary=DemoAccountExecutionMutationSummaryV1(
            mutated=True,
            local_simulation_only=True,
            engine_invoked=True,
            notes="Mutation applied to local demo account state only.",
        ),
        before_account_snapshot=before_account_snapshot,
        after_account_snapshot=after_account_snapshot,
        engine_fill=outcome.fill.model_dump(mode="json"),
        engine_snapshot=outcome.snapshot.model_dump(mode="json"),
        requested_at=request.requested_at.astimezone(UTC).replace(microsecond=0),
        metadata=dict(sorted((request.metadata or {}).items())),
        execution_result_hash="sha256:placeholder",
    )
    return result.model_copy(update={"execution_result_hash": _execution_result_hash(result)})


def build_demo_account_execution_manifest(
    *,
    results: list[DemoAccountExecutionResultV1],
    generated_at: datetime | None = None,
    manifest_path: Path = DEFAULT_DEMO_ACCOUNT_EXECUTION_ADAPTER_MANIFEST_PATH,
    metadata: dict[str, Any] | None = None,
) -> DemoAccountExecutionAdapterManifestV1:
    ts = (generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    status_counts = Counter([row.status.value for row in results])
    payload = {
        "schema_version": "agent_arena.demo_account_execution_adapter_manifest.v1",
        "total_requests": len(results),
        "executed_count": len([row for row in results if row.status == DemoAccountExecutionStatusV1.EXECUTED_LOCAL_SIMULATION]),
        "dry_run_count": len([row for row in results if row.status == DemoAccountExecutionStatusV1.DRY_RUN_ONLY]),
        "disabled_count": len([row for row in results if row.status == DemoAccountExecutionStatusV1.EXECUTION_DISABLED]),
        "rejected_count": len([row for row in results if row.status == DemoAccountExecutionStatusV1.REJECTED]),
        "status_counts": dict(sorted(status_counts.items())),
        "result_hashes": [row.execution_result_hash for row in results],
        "metadata": dict(sorted((metadata or {}).items())),
    }
    manifest = DemoAccountExecutionAdapterManifestV1(
        generated_at=ts,
        total_requests=payload["total_requests"],
        executed_count=payload["executed_count"],
        dry_run_count=payload["dry_run_count"],
        disabled_count=payload["disabled_count"],
        rejected_count=payload["rejected_count"],
        status_counts=payload["status_counts"],
        result_hashes=payload["result_hashes"],
        manifest_hash=canonical_json_hash(payload),
        metadata=payload["metadata"],
    )
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return manifest
