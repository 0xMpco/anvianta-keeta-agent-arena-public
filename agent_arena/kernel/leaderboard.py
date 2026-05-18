from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.kernel.agent_registry import active_agents_by_id, load_agent_registry
from agent_arena.reputation.metrics import (
    LeaderboardScoreConfigV0,
    activity_adjusted_score_v0,
    leaderboard_score_v0,
)
from agent_arena.storage.jsonl_store import read_jsonl


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def build_leaderboard(
    *,
    registry_path: Path,
    paper_round_result_path: Path,
    snapshots_path: Path,
    orders_path: Path,
    fills_path: Path,
    score_cfg: LeaderboardScoreConfigV0 | None = None,
) -> dict[str, Any]:
    registry = load_agent_registry(registry_path)
    active = active_agents_by_id(registry_path)
    fills = read_jsonl(fills_path)
    orders = read_jsonl(orders_path)
    snapshots = read_jsonl(snapshots_path)
    round_result = json.loads(paper_round_result_path.read_text(encoding="utf-8"))
    round_id = str(round_result.get("round_id") or "")

    # Keep leaderboard deterministic for append-only ledgers by selecting rows
    # for this round and deduplicating repeated reruns by stable IDs.
    order_map: dict[str, dict[str, Any]] = {}
    for row in orders:
        if str(row.get("round_id") or "") != round_id:
            continue
        key = str(row.get("order_id") or "")
        if key and key not in order_map:
            order_map[key] = row
    orders = [order_map[key] for key in sorted(order_map.keys())]

    fill_map: dict[str, dict[str, Any]] = {}
    for row in fills:
        if str(row.get("round_id") or "") != round_id:
            continue
        key = str(row.get("fill_id") or "")
        if key and key not in fill_map:
            fill_map[key] = row
    fills = [fill_map[key] for key in sorted(fill_map.keys())]

    snapshot_map: dict[str, dict[str, Any]] = {}
    for row in snapshots:
        if str(row.get("round_id") or "") != round_id:
            continue
        key = str(row.get("snapshot_id") or "")
        if key and key not in snapshot_map:
            snapshot_map[key] = row
    snapshots = [snapshot_map[key] for key in sorted(snapshot_map.keys())]

    fills_by_agent: dict[str, list[dict[str, Any]]] = {}
    for row in fills:
        fills_by_agent.setdefault(str(row.get("agent_id") or ""), []).append(row)

    orders_by_agent: dict[str, list[dict[str, Any]]] = {}
    for row in orders:
        orders_by_agent.setdefault(str(row.get("agent_id") or ""), []).append(row)

    snapshots_by_agent: dict[str, list[dict[str, Any]]] = {}
    for row in snapshots:
        snapshots_by_agent.setdefault(str(row.get("agent_id") or ""), []).append(row)

    round_agents = {str(agent.get("agent_id")): agent for agent in round_result.get("agents") or []}
    rows: list[dict[str, Any]] = []
    ignored_disabled_agents: list[str] = []
    missing_in_registry: list[str] = []

    for agent in registry.agents:
        if agent.status == "DISABLED":
            ignored_disabled_agents.append(agent.agent_id)
            continue
        if agent.agent_id not in round_agents:
            missing_in_registry.append(agent.agent_id)
            continue

        result_agent = round_agents[agent.agent_id]
        start_eq = _safe_float(result_agent.get("starting_equity"), agent.starting_equity)
        final_eq = _safe_float(result_agent.get("equity"), start_eq)
        net_pnl = final_eq - start_eq
        net_pnl_pct = (net_pnl / start_eq) * 100.0 if start_eq else 0.0
        max_dd = _safe_float(result_agent.get("max_drawdown"), 0.0)
        max_drawdown_pct = (max_dd / start_eq) * 100.0 if start_eq else 0.0

        order_rows = orders_by_agent.get(agent.agent_id, [])
        fill_rows = fills_by_agent.get(agent.agent_id, [])
        snapshot_rows = snapshots_by_agent.get(agent.agent_id, [])

        pending_orders = sum(1 for row in order_rows if str(row.get("status")) == "PENDING_NO_NEXT_CONTEXT")
        no_action_count = sum(1 for row in order_rows if str(row.get("status")) == "NO_ACTION")
        risk_violations = sum(1 for row in order_rows if str(row.get("status", "")).startswith("REJECTED"))
        trade_count = sum(1 for row in order_rows if str(row.get("status")) in {"FILLED", "CLAMPED_AND_FILLED"})
        fill_count = len(fill_rows)
        decision_count = len(order_rows)
        win_count = sum(1 for row in fill_rows if _safe_float(row.get("realized_pnl_delta")) > 0.0)
        loss_count = sum(1 for row in fill_rows if _safe_float(row.get("realized_pnl_delta")) < 0.0)
        trade_activity_rate = (trade_count / decision_count) if decision_count else 0.0
        no_trade_rate = (no_action_count / decision_count) if decision_count else 1.0

        score = leaderboard_score_v0(
            net_pnl_pct=net_pnl_pct,
            max_drawdown_pct=max_drawdown_pct,
            risk_violations=risk_violations,
            cfg=score_cfg,
        )
        activity_adjusted_score = activity_adjusted_score_v0(
            raw_score=score,
            trade_activity_rate=trade_activity_rate,
            no_trade_rate=no_trade_rate,
            fill_count=fill_count,
            cfg=score_cfg,
        )
        cfg = score_cfg or LeaderboardScoreConfigV0()
        insufficient_activity = fill_count < cfg.minimum_fill_count or trade_activity_rate < cfg.minimum_trade_activity_rate
        activity_labels = []
        if fill_count == 0:
            activity_labels.append("CAPITAL_PRESERVATION")
        if insufficient_activity:
            activity_labels.append("INSUFFICIENT_ACTIVITY")
            activity_labels.append("NOT_A_TRADING_WINNER")
        is_trading_activity_eligible = not insufficient_activity
        minimum_activity_warning = (
            f"insufficient trading activity: fill_count={fill_count}, trade_activity_rate={trade_activity_rate:.3f}"
            if insufficient_activity
            else ""
        )
        rows.append(
            {
                "agent_id": agent.agent_id,
                "display_name": agent.display_name,
                "strategy_label": str(agent.metadata.get("strategy_label") or agent.metadata.get("strategy_hint") or "UNKNOWN"),
                "final_equity": final_eq,
                "net_pnl": net_pnl,
                "net_pnl_pct": net_pnl_pct,
                "decision_count": decision_count,
                "trade_count": trade_count,
                "fill_count": fill_count,
                "trade_activity_rate": trade_activity_rate,
                "no_trade_rate": no_trade_rate,
                "win_count": win_count,
                "loss_count": loss_count,
                "max_drawdown_pct": max_drawdown_pct,
                "risk_violations": risk_violations,
                "pending_orders": pending_orders,
                "no_action_count": no_action_count,
                "score": score,
                "activity_adjusted_score": activity_adjusted_score,
                "minimum_activity_warning": minimum_activity_warning,
                "activity_labels": activity_labels,
                "is_trading_activity_eligible": is_trading_activity_eligible,
                "snapshot_count": len(snapshot_rows),
            }
        )

    rows.sort(
        key=lambda row: (
            not bool(row["is_trading_activity_eligible"]),
            -float(row["activity_adjusted_score"]),
            -float(row["score"]),
            -float(row["final_equity"]),
            row["agent_id"],
        )
    )
    for rank, row in enumerate(rows, start=1):
        row["rank"] = rank

    return {
        "schema_version": "agent_arena.leaderboard.v1",
        "generated_at": _utc_now(),
        "scoring_version": "leaderboard_v0_activity_aware",
        "scoring_formula": "score = net_pnl_pct - max_drawdown_pct - risk_violation_penalty; rank uses activity_adjusted_score with minimum activity gate",
        "risk_violation_penalty_per_count": (score_cfg or LeaderboardScoreConfigV0()).risk_violation_penalty_per_count,
        "minimum_fill_count": (score_cfg or LeaderboardScoreConfigV0()).minimum_fill_count,
        "minimum_trade_activity_rate": (score_cfg or LeaderboardScoreConfigV0()).minimum_trade_activity_rate,
        "round_id": round_id,
        "rows": rows,
        "registry_summary": {
            "total_agents": len(registry.agents),
            "active_agents": len(active),
            "ignored_disabled_agents": sorted(ignored_disabled_agents),
            "active_agents_missing_round_result": sorted(missing_in_registry),
        },
    }
