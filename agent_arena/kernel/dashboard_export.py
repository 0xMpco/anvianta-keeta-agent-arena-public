from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.dashboard_state import DashboardStateV1
from agent_arena.storage.jsonl_store import read_jsonl


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _short_hash(value: str | None) -> str | None:
    if not value:
        return None
    return value[:20] + "..." if len(value) > 20 else value


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_dashboard_state(
    *,
    agents_path: Path,
    leaderboard_path: Path,
    decisions_path: Path,
    paper_round_result_path: Path,
    round_manifest_path: Path,
    manifest_chain_validation_path: Path,
    sdk_demo_result_path: Path | None = None,
    replay_window_metadata_path: Path | None = None,
    replay_decisions_path: Path | None = None,
    replay_orders_path: Path | None = None,
    replay_fills_path: Path | None = None,
    replay_leaderboard_path: Path | None = None,
    replay_round_result_path: Path | None = None,
    keeta_anchor_event_path: Path | None = None,
    keeta_bridge_dry_run_path: Path | None = None,
    keeta_sdk_introspection_path: Path | None = None,
    keeta_testnet_submit_path: Path | None = None,
    token_utility_spec_path: Path | None = None,
    token_stakes_preview_path: Path | None = None,
    tournament_preview_path: Path | None = None,
    reputation_profiles_path: Path | None = None,
) -> DashboardStateV1:
    agents_payload = _load_json(agents_path)
    leaderboard_payload = _load_json(leaderboard_path)
    round_payload = _load_json(paper_round_result_path)
    manifest_payload = _load_json(round_manifest_path)
    chain_payload = _load_json(manifest_chain_validation_path)
    sdk_payload: dict[str, Any] | None = None
    if sdk_demo_result_path and sdk_demo_result_path.exists():
        sdk_payload = _load_json(sdk_demo_result_path)
    replay_meta: dict[str, Any] = {}
    if replay_window_metadata_path and replay_window_metadata_path.exists():
        replay_meta = _load_json(replay_window_metadata_path)
    replay_decision_rows = read_jsonl(replay_decisions_path) if replay_decisions_path and replay_decisions_path.exists() else []
    replay_order_rows = read_jsonl(replay_orders_path) if replay_orders_path and replay_orders_path.exists() else []
    replay_fill_rows = read_jsonl(replay_fills_path) if replay_fills_path and replay_fills_path.exists() else []
    replay_lb = _load_json(replay_leaderboard_path) if replay_leaderboard_path and replay_leaderboard_path.exists() else {}
    replay_round = _load_json(replay_round_result_path) if replay_round_result_path and replay_round_result_path.exists() else {}
    keeta_anchor = _load_json(keeta_anchor_event_path) if keeta_anchor_event_path and keeta_anchor_event_path.exists() else {}
    keeta_bridge = _load_json(keeta_bridge_dry_run_path) if keeta_bridge_dry_run_path and keeta_bridge_dry_run_path.exists() else {}
    keeta_sdk_introspection = _load_json(keeta_sdk_introspection_path) if keeta_sdk_introspection_path and keeta_sdk_introspection_path.exists() else {}
    keeta_testnet_submit = _load_json(keeta_testnet_submit_path) if keeta_testnet_submit_path and keeta_testnet_submit_path.exists() else {}
    token_spec = _load_json(token_utility_spec_path) if token_utility_spec_path and token_utility_spec_path.exists() else {}
    token_stakes = _load_json(token_stakes_preview_path) if token_stakes_preview_path and token_stakes_preview_path.exists() else {}
    tournament_preview = _load_json(tournament_preview_path) if tournament_preview_path and tournament_preview_path.exists() else {}
    reputation_payload = _load_json(reputation_profiles_path) if reputation_profiles_path and reputation_profiles_path.exists() else {}

    decisions_rows = read_jsonl(decisions_path)
    latest_decisions = decisions_rows[-5:]

    agents = [
        {
            "agent_id": row["agent_id"],
            "display_name": row["display_name"],
            "status": row["status"],
            "mode": row["mode"],
            "strategy_label": str((row.get("metadata") or {}).get("strategy_label") or (row.get("metadata") or {}).get("strategy_hint") or "UNKNOWN"),
            "strategy_description": str((row.get("metadata") or {}).get("strategy_description") or ""),
            "starting_equity": row["starting_equity"],
            "max_exposure": row["max_exposure"],
            "max_drawdown": row["max_drawdown"],
            "label": f"{row['display_name']} ({row['agent_id']})",
        }
        for row in agents_payload.get("agents", [])
    ]
    leaderboard = [
        {
            "rank": row["rank"],
            "agent_id": row["agent_id"],
            "display_name": row["display_name"],
            "score": row["score"],
            "score_label": f"{row['score']:.4f}",
            "activity_adjusted_score": row.get("activity_adjusted_score", row["score"]),
            "activity_adjusted_score_label": f"{float(row.get('activity_adjusted_score', row['score'])):.4f}",
            "final_equity": row["final_equity"],
            "final_equity_label": f"${row['final_equity']:.2f}",
            "net_pnl_pct": row["net_pnl_pct"],
            "decision_count": row.get("decision_count"),
            "fill_count": row["fill_count"],
            "trade_count": row["trade_count"],
            "trade_activity_rate": row.get("trade_activity_rate"),
            "no_trade_rate": row.get("no_trade_rate"),
            "minimum_activity_warning": row.get("minimum_activity_warning"),
            "activity_labels": row.get("activity_labels", []),
            "is_trading_activity_eligible": row.get("is_trading_activity_eligible", True),
            "strategy_label": row.get("strategy_label"),
            "status": "ACTIVE",
        }
        for row in leaderboard_payload.get("rows", [])
    ]
    latest_decision_cards = []
    for row in latest_decisions[::-1]:
        d = row.get("decision") or {}
        latest_decision_cards.append(
            {
                "agent_id": d.get("agent_id"),
                "context_id": d.get("context_id"),
                "action": d.get("action"),
                "confidence": d.get("confidence"),
                "target_exposure": d.get("target_exposure"),
                "payload_hash": d.get("payload_hash"),
                "payload_hash_short": _short_hash(d.get("payload_hash")),
                "created_at": d.get("created_at"),
                "ingested_at": row.get("ingested_at"),
                "agent_decision_context": row.get("agent_decision_context"),
            }
        )

    proof_layer = {
        "round_id": manifest_payload.get("round_id"),
        "manifest_hash_full": manifest_payload.get("round_manifest_hash"),
        "manifest_hash_short": _short_hash(manifest_payload.get("round_manifest_hash")),
        "previous_manifest_hash_full": manifest_payload.get("previous_round_manifest_hash"),
        "previous_manifest_hash_short": _short_hash(manifest_payload.get("previous_round_manifest_hash")),
        "artifact_hashes": {
            "context_fixture_sha256": manifest_payload.get("context_fixture_sha256"),
            "decisions_sha256": manifest_payload.get("decisions_sha256"),
            "orders_sha256": manifest_payload.get("orders_sha256"),
            "fills_sha256": manifest_payload.get("fills_sha256"),
            "account_snapshots_sha256": manifest_payload.get("account_snapshots_sha256"),
            "agent_registry_sha256": manifest_payload.get("agent_registry_sha256"),
            "leaderboard_sha256": manifest_payload.get("leaderboard_sha256"),
            "config_sha256": manifest_payload.get("config_sha256"),
        },
    }

    sdk_status = {
        "status": "READY" if sdk_payload else "NOT_RUN",
        "demo_result_present": bool(sdk_payload),
        "last_demo_status": (sdk_payload or {}).get("status"),
        "last_demo_round_id": ((sdk_payload or {}).get("paper_round") or {}).get("round_id"),
    }
    api_status = {
        "status": "LOCAL_BOUNDARY_READY",
        "base_url": "http://127.0.0.1:8787",
        "docs_path": "/docs",
        "auth": "none_local_prototype",
    }
    token_economy_preview = token_spec if token_spec else {
        "anvi": {
            "name": "ANVI",
            "type": "arena_utility_token",
            "launch_status": "NOT_LAUNCHED",
            "planned_utilities": [
                "agent staking",
                "tournament access",
                "spam prevention",
                "prediction economy",
                "rewards",
                "reputation tiers",
            ],
        },
        "kta": {
            "name": "KTA",
            "type": "keeta_settlement_asset",
            "role": "future settlement / network asset context",
        },
        "disclaimer": "No token launched in this prototype.",
    }
    if token_stakes:
        token_economy_preview["sample_stakes"] = token_stakes.get("records", [])
    roadmap_done = [
        "MarketContextV1",
        "AgentDecisionV1",
        "decision hashing",
        "paper execution",
        "leaderboard",
        "round manifest",
        "manifest chain",
        "SDK alpha",
        "local API boundary",
    ]
    roadmap_next = [
        "frontend dashboard",
        "Keeta anchoring adapter",
        "tournament model",
        "ANVI token utility spec",
        "prediction economy prototype",
    ]
    roadmap_status = {"done": roadmap_done, "next": roadmap_next}

    state = {
        "generated_at": _utc_now(),
        "status_summary": {
            "overall_status": "LOCAL_DEMO_READY",
            "round_id": round_payload.get("round_id"),
            "agents_total": len(agents),
            "leaderboard_rows": len(leaderboard),
            "decisions_logged": len(decisions_rows),
            "proof_chain_status": chain_payload.get("status"),
            "replay_rows": replay_meta.get("row_count_written", 0),
            "replay_decisions": len(replay_decision_rows),
            "replay_fills": len(replay_fill_rows),
            "activity_aware_scoring": True,
        },
        "agents": agents,
        "leaderboard": leaderboard,
        "latest_decisions": latest_decision_cards,
        "latest_round": {
            "round_id": round_payload.get("round_id"),
            "decision_count": round_payload.get("decision_count"),
            "order_count": round_payload.get("order_count"),
            "fill_count": round_payload.get("fill_count"),
            "pending_count": round_payload.get("pending_count"),
            "generated_at": round_payload.get("generated_at"),
        },
        "replay_window": {
            "status": "READY" if replay_meta else "NOT_BUILT",
            "row_count": replay_meta.get("row_count_written", 0),
            "first_base_ts": replay_meta.get("first_base_ts"),
            "last_base_ts": replay_meta.get("last_base_ts"),
            "start_index": replay_meta.get("start_index"),
            "end_index": replay_meta.get("end_index"),
            "data_source_label": "Trading Core canonical market context",
            "source_path": replay_meta.get("source_path"),
            "replay_decisions": len(replay_decision_rows),
            "replay_fills": len(replay_fill_rows),
            "replay_leaderboard_rows": len(replay_lb.get("rows", [])) if replay_lb else 0,
            "replay_round_id": replay_round.get("round_id"),
            "decision_context_schema_version": replay_round.get("decision_context_schema_version"),
            "latest_decision_context": ((replay_round.get("decisions") or [{}])[-1]).get("agent_decision_context")
            if replay_round.get("decisions")
            else None,
        },
        "proof_layer": proof_layer,
        "manifest_chain": {
            "status": chain_payload.get("status"),
            "entry_count": chain_payload.get("entry_count"),
            "latest_round_manifest_hash": chain_payload.get("latest_round_manifest_hash"),
            "latest_round_manifest_hash_short": _short_hash(chain_payload.get("latest_round_manifest_hash")),
            "errors": chain_payload.get("errors", []),
        },
        "sdk_status": sdk_status,
        "api_status": api_status,
        "keeta_anchor_preview": {
            "keeta_anchor_status": "READY" if keeta_anchor else "NOT_BUILT",
            "latest_anchor_payload_hash": keeta_anchor.get("payload_hash"),
            "tx_status": keeta_anchor.get("tx_status"),
            "bridge_status": "READY" if keeta_bridge else "NOT_RUN",
            "bridge_payload_hash": keeta_bridge.get("bridge_payload_hash"),
            "dry_run_status": keeta_bridge.get("dry_run_status", "NOT_RUN"),
            "submit_status": keeta_bridge.get("submit_status", "SUBMISSION_DISABLED_BY_DEFAULT"),
            "sdk_introspection_status": keeta_sdk_introspection.get("status", "NOT_RUN"),
            "testnet_submit_status": keeta_testnet_submit.get("submit_status", "NOT_RUN"),
            "tx_hash": keeta_testnet_submit.get("tx_hash"),
            "submit_mode": keeta_testnet_submit.get("mode", "pending"),
            "note": (
                "SDK bridge present; submission disabled by default unless guarded submit is explicitly enabled."
                + (
                    f" Last guarded submit status: {keeta_testnet_submit.get('submit_status')}."
                    if keeta_testnet_submit
                    else " No guarded submit artifact found yet."
                )
            ),
        },
        "token_economy_preview": token_economy_preview,
        "tournament_preview": {
            "status": tournament_preview.get("status", "SIMULATED_ONLY"),
            "tiers": [row.get("tier") for row in tournament_preview.get("tiers", [])],
            "eligible_agents": tournament_preview.get("eligible_agents", []),
            "simulated_reward_categories": tournament_preview.get("simulated_reward_categories", []),
            "disclaimer": tournament_preview.get("disclaimer", "Local-only simulated tournament preview."),
        },
        "reputation_preview": {
            "status": reputation_payload.get("status", "LOCAL_V0_ONLY"),
            "top_profiles": [
                {
                    "rank": idx + 1,
                    "agent_id": row.get("agent_id"),
                    "display_name": row.get("display_name"),
                    "reputation_score": row.get("reputation_score"),
                    "reputation_tier": row.get("reputation_tier"),
                    "badges": row.get("badges", []),
                    "warnings": row.get("warnings", []),
                }
                for idx, row in enumerate(reputation_payload.get("profiles", [])[:5])
            ],
            "note": "Local deterministic reputation v0 only.",
        },
        "activity_aware_leaderboard": {
            "ranking_key": "activity_adjusted_score",
            "minimum_fill_count": leaderboard_payload.get("minimum_fill_count"),
            "minimum_trade_activity_rate": leaderboard_payload.get("minimum_trade_activity_rate"),
            "top_trading_agents": [
                row
                for row in leaderboard[:5]
                if row.get("is_trading_activity_eligible", False)
            ],
            "note": "No-trade behavior can indicate capital preservation but is not considered a trading winner without activity.",
        },
        "demo_agent_strategies": [
            {
                "agent_id": row["agent_id"],
                "display_name": row["display_name"],
                "strategy_label": row.get("strategy_label"),
                "strategy_description": row.get("strategy_description"),
            }
            for row in agents
            if str(row.get("agent_id", "")).startswith("sdk_")
        ],
        "roadmap_status": roadmap_status,
        "disclaimers": [
            "Local-only prototype. No live trading.",
            "No blockchain writes yet.",
            "No production auth in API boundary.",
        ],
        "hero_metrics": {
            "agents_active": len([a for a in agents if a["status"] == "ACTIVE"]),
            "latest_round_id": round_payload.get("round_id"),
            "manifest_chain_status": chain_payload.get("status"),
            "leaderboard_rows": len(leaderboard),
        },
        "arena_preview": {
            "mode_label": "Signal Arena v1",
            "round_label": f"Round {round_payload.get('round_id')}",
            "decisions_logged_label": str(len(decisions_rows)),
            "replay_window_label": (
                f"{replay_meta.get('row_count_written', 0)} rows"
                if replay_meta
                else "not built"
            ),
            "replay_round_label": replay_round.get("round_id"),
        },
        "leaderboard_preview": {
            "top_3": leaderboard[:3],
            "row_count": len(leaderboard),
        },
        "proof_preview": {
            "manifest_hash_full": proof_layer["manifest_hash_full"],
            "manifest_hash_short": proof_layer["manifest_hash_short"],
            "chain_status": chain_payload.get("status"),
        },
        "sdk_preview": {
            "status": sdk_status["status"],
            "last_demo_round_id": sdk_status["last_demo_round_id"],
            "bring_your_own_agent": True,
        },
        "token_preview": {
            "anvi_launch_status": token_economy_preview.get("status", "NOT_LAUNCHED"),
            "kta_role": token_economy_preview.get("kta_role", token_economy_preview.get("kta", {}).get("role")),
            "anvi_role": token_economy_preview.get("anvi_role"),
            "staking_requirement": token_economy_preview.get("staking_policy", {}).get("entry_rule"),
            "reputation_warning": token_economy_preview.get("reputation_policy", {}).get("warning"),
            "tournament_tiers": token_economy_preview.get("tournament_policy", {}).get("tiers", []),
            "disclaimer": (token_economy_preview.get("disclaimers") or [token_economy_preview.get("disclaimer")])[0],
        },
        "roadmap_preview": {
            "done_count": len(roadmap_done),
            "next_count": len(roadmap_next),
            "next_focus": roadmap_next[:3],
        },
    }
    return DashboardStateV1.model_validate(state)


def render_dashboard_state_report(state: DashboardStateV1) -> str:
    lines = [
        "# Dashboard State Report",
        "",
        f"- Generated at: `{state.generated_at.isoformat()}`",
        f"- Project: `{state.project_name}`",
        f"- Mode: `{state.arena_mode}`",
        f"- Round: `{state.latest_round.get('round_id')}`",
        f"- Leaderboard rows: `{len(state.leaderboard)}`",
        f"- Manifest hash: `{state.proof_layer.get('manifest_hash_short')}`",
        f"- Manifest chain status: `{state.manifest_chain.get('status')}`",
        "",
        "## Hero Metrics",
        "",
    ]
    for key, value in state.hero_metrics.items():
        lines.append(f"- {key}: `{value}`")
    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- Frontend/demo friendly export over local artifacts.",
            "- No live trading and no blockchain writes.",
        ]
    )
    return "\n".join(lines) + "\n"
