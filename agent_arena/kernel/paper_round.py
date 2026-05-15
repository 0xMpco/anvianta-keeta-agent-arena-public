from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from agent_arena.contracts.execution_result import (
    AccountSnapshotV1,
    PaperFillV1,
    PaperOrderV1,
    PaperRoundResultV1,
)
from agent_arena.contracts.market_context import MarketContextV1
from agent_arena.kernel.agent_registry import active_agents_by_id, disabled_agents_by_id
from agent_arena.paper.account import PaperAccountState
from agent_arena.paper.execution import PaperExecutionConfig, clamp_or_reject_exposure, execute_fill
from agent_arena.storage.jsonl_store import read_jsonl


def _utc_now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


@dataclass
class PaperRoundArtifacts:
    orders: list[PaperOrderV1]
    fills: list[PaperFillV1]
    snapshots: list[AccountSnapshotV1]
    result: PaperRoundResultV1


def _hash_inputs(context_rows: list[dict[str, Any]], decision_rows: list[dict[str, Any]], config: PaperExecutionConfig) -> str:
    blob = {
        "contexts": context_rows,
        "decisions": decision_rows,
        "config": {
            "fee_bps": config.fee_bps,
            "slippage_bps": config.slippage_bps,
            "starting_equity": str(config.starting_equity),
            "max_exposure": config.max_exposure,
            "clamp_exposure": config.clamp_exposure,
        },
    }
    text = json.dumps(blob, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _order_key(decision_record: dict[str, Any]) -> tuple[str, str]:
    decision = decision_record.get("decision") or {}
    return (str(decision.get("created_at") or ""), str(decision.get("payload_hash") or ""))


def run_paper_round(
    *,
    context_fixture_path: Path,
    decisions_path: Path,
    registry_path: Path | None = None,
    config: PaperExecutionConfig | None = None,
) -> PaperRoundArtifacts:
    cfg = config or PaperExecutionConfig()
    context_rows = read_jsonl(context_fixture_path)
    decision_rows = read_jsonl(decisions_path)
    contexts = [MarketContextV1.model_validate(row) for row in context_rows]
    contexts.sort(key=lambda row: row.base_ts)
    context_index = {ctx.context_id: idx for idx, ctx in enumerate(contexts)}
    by_agent: dict[str, PaperAccountState] = {}
    registry_agents = active_agents_by_id(registry_path) if registry_path else {}
    disabled_agents = disabled_agents_by_id(registry_path) if registry_path else {}

    round_id = f"round_{_hash_inputs(context_rows, decision_rows, cfg)}"
    orders: list[PaperOrderV1] = []
    fills: list[PaperFillV1] = []
    snapshots: list[AccountSnapshotV1] = []

    pending_count = 0
    rejected_count = 0
    no_action_count = 0

    sorted_decisions = sorted(decision_rows, key=_order_key)
    for idx, record in enumerate(sorted_decisions, start=1):
        decision = record.get("decision") or {}
        context_id = str(decision.get("context_id") or "")
        agent_id = str(decision.get("agent_id") or "")
        action = str(decision.get("action") or "")
        payload_hash = str(decision.get("payload_hash") or "")
        created_at = datetime.fromisoformat(str(decision.get("created_at")).replace("Z", "+00:00"))
        symbol = contexts[0].symbol if contexts else "BTCUSDT"
        raw_exposure = float(decision.get("target_exposure") or 0.0)
        order_id = f"{round_id}_ord_{idx:04d}"

        if agent_id not in by_agent:
            if registry_path and agent_id not in registry_agents:
                status = "REJECTED_AGENT_DISABLED" if agent_id in disabled_agents else "REJECTED_AGENT_NOT_REGISTERED"
                reason = "agent is disabled in registry" if agent_id in disabled_agents else "agent missing from active registry"
                rejected_count += 1
                orders.append(
                    PaperOrderV1(
                        round_id=round_id,
                        order_id=order_id,
                        decision_hash=payload_hash,
                        decision_action=action,  # type: ignore[arg-type]
                        agent_id=agent_id,
                        symbol=symbol,
                        context_id=context_id,
                        submitted_at=created_at,
                        target_exposure=raw_exposure,
                        clamped_exposure=0.0,
                        status=status,
                        status_reason=reason,
                    )
                )
                continue
            start_eq = cfg.starting_equity
            max_exposure = cfg.max_exposure
            if registry_path:
                reg = registry_agents[agent_id]
                start_eq = Decimal(str(reg.starting_equity))
                max_exposure = float(reg.max_exposure)
            by_agent[agent_id] = PaperAccountState.create(
                agent_id=agent_id,
                symbol=symbol,
                starting_equity=start_eq,
                max_exposure=max_exposure,
            )
        account = by_agent[agent_id]

        if context_id not in context_index:
            rejected_count += 1
            orders.append(
                PaperOrderV1(
                    round_id=round_id,
                    order_id=order_id,
                    decision_hash=payload_hash,
                    decision_action=action,  # type: ignore[arg-type]
                    agent_id=agent_id,
                    symbol=symbol,
                    context_id=context_id,
                    submitted_at=created_at,
                    target_exposure=raw_exposure,
                    clamped_exposure=0.0,
                    status="REJECTED_INVALID_BINDING",
                    status_reason="context_id not present in fixture set",
                )
            )
            continue

        account_cfg = PaperExecutionConfig(
            fee_bps=cfg.fee_bps,
            slippage_bps=cfg.slippage_bps,
            starting_equity=account.starting_equity,
            max_exposure=account.max_exposure,
            clamp_exposure=cfg.clamp_exposure,
        )
        clamp_status, clamped_exposure, clamp_reason = clamp_or_reject_exposure(raw_exposure, account_cfg)
        if action in {"NO_TRADE", "CLOSE"}:
            clamped_exposure = 0.0

        if clamp_status.startswith("REJECTED"):
            rejected_count += 1
            orders.append(
                PaperOrderV1(
                    round_id=round_id,
                    order_id=order_id,
                    decision_hash=payload_hash,
                    decision_action=action,  # type: ignore[arg-type]
                    agent_id=agent_id,
                    symbol=symbol,
                    context_id=context_id,
                    submitted_at=created_at,
                    target_exposure=raw_exposure,
                    clamped_exposure=0.0,
                    status=clamp_status,
                    status_reason=clamp_reason,
                )
            )
            continue

        context_i = context_index[context_id]
        if action == "NO_TRADE":
            no_action_count += 1
            orders.append(
                PaperOrderV1(
                    round_id=round_id,
                    order_id=order_id,
                    decision_hash=payload_hash,
                    decision_action="NO_TRADE",
                    agent_id=agent_id,
                    symbol=symbol,
                    context_id=context_id,
                    submitted_at=created_at,
                    target_exposure=raw_exposure,
                    clamped_exposure=0.0,
                    status="NO_ACTION",
                    status_reason="NO_TRADE decision",
                )
            )
            continue

        next_i = context_i + 1
        if next_i >= len(contexts):
            pending_count += 1
            orders.append(
                PaperOrderV1(
                    round_id=round_id,
                    order_id=order_id,
                    decision_hash=payload_hash,
                    decision_action=action,  # type: ignore[arg-type]
                    agent_id=agent_id,
                    symbol=symbol,
                    context_id=context_id,
                    submitted_at=created_at,
                    target_exposure=raw_exposure,
                    clamped_exposure=clamped_exposure,
                    status="PENDING_NO_NEXT_CONTEXT",
                    status_reason="no next context available for deterministic fill",
                )
            )
            continue

        fill_context = contexts[next_i]
        order_status = "FILLED" if clamp_status == "OK" else "CLAMPED_AND_FILLED"
        orders.append(
            PaperOrderV1(
                round_id=round_id,
                order_id=order_id,
                decision_hash=payload_hash,
                decision_action=action,  # type: ignore[arg-type]
                agent_id=agent_id,
                symbol=symbol,
                context_id=context_id,
                submitted_at=created_at,
                target_exposure=raw_exposure,
                clamped_exposure=clamped_exposure,
                status=order_status,
                status_reason=clamp_reason,
            )
        )

        fill_result = execute_fill(
            account=account,
            action=action,
            target_exposure=clamped_exposure,
            symbol=symbol,
            context_id=fill_context.context_id,
            ts=fill_context.base_ts,
            reference_price=fill_context.base_close,
            config=account_cfg,
        )
        fill_id = f"{round_id}_fill_{len(fills)+1:04d}"
        fills.append(
            PaperFillV1(
                round_id=round_id,
                fill_id=fill_id,
                order_id=order_id,
                agent_id=agent_id,
                symbol=symbol,
                side=action,  # type: ignore[arg-type]
                filled_exposure=abs(clamped_exposure),
                reference_price=fill_result["reference_price"],
                fill_price=fill_result["fill_price"],
                fee_bps=cfg.fee_bps,
                slippage_bps=cfg.slippage_bps,
                fee_notional=fill_result["fee_notional"],
                realized_pnl_delta=fill_result["realized_pnl_delta"],
                filled_at_context_id=fill_context.context_id,
                filled_at_ts=fill_context.base_ts,
            )
        )

        snapshots.append(
            AccountSnapshotV1(
                round_id=round_id,
                snapshot_id=f"{round_id}_snap_{len(snapshots)+1:04d}",
                agent_id=agent_id,
                context_id=fill_context.context_id,
                ts=fill_context.base_ts,
                cash=account.cash,
                realized_pnl=account.realized_pnl,
                unrealized_pnl=account.unrealized_pnl,
                equity=account.equity,
                max_drawdown=account.max_drawdown,
                current_position_side=account.current_position.side,
                current_position_exposure=account.current_position.exposure,
                mark_price=account.current_position.mark_price,
            )
        )

    agents_result: list[dict[str, Any]] = []
    for agent_id, account in sorted(by_agent.items()):
        agents_result.append(
            {
                "agent_id": agent_id,
                "starting_equity": str(account.starting_equity),
                "cash": str(account.cash),
                "realized_pnl": str(account.realized_pnl),
                "unrealized_pnl": str(account.unrealized_pnl),
                "equity": str(account.equity),
                "max_drawdown": str(account.max_drawdown),
                "position_side": account.current_position.side,
                "position_exposure": account.current_position.exposure,
            }
        )

    result = PaperRoundResultV1(
        round_id=round_id,
        generated_at=_utc_now(),
        context_count=len(contexts),
        decision_count=len(sorted_decisions),
        order_count=len(orders),
        fill_count=len(fills),
        pending_count=pending_count,
        no_action_count=no_action_count,
        rejected_count=rejected_count,
        agents=agents_result,
    )
    return PaperRoundArtifacts(orders=orders, fills=fills, snapshots=snapshots, result=result)
