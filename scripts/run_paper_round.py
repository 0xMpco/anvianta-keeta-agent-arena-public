from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_arena.kernel.paper_round import run_paper_round
from agent_arena.paper.execution import PaperExecutionConfig
from agent_arena.paper.ledger import append_fills, append_orders, append_snapshots


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONTEXTS = ROOT / "tests" / "fixtures" / "market_context_fixture_v1.jsonl"
DEFAULT_REPLAY_CONTEXTS = ROOT / "runtime" / "contexts" / "replay_window_v1.jsonl"
DEFAULT_DECISIONS = ROOT / "runtime" / "decisions" / "decisions_v1.jsonl"
DEFAULT_REPLAY_DECISIONS = ROOT / "runtime" / "decisions" / "replay_decisions_v1.jsonl"
DEFAULT_LEDGER = ROOT / "runtime" / "paper_ledger"
DEFAULT_REPLAY_LEDGER = ROOT / "runtime" / "replay_runs"
DEFAULT_REGISTRY = ROOT / "runtime" / "agents" / "agents_v1.json"


def _report_text(artifacts, *, contexts_path: Path, decisions_path: Path, cfg: PaperExecutionConfig) -> str:
    lines = [
        "# Paper Round Report",
        "",
        f"- Round ID: `{artifacts.result.round_id}`",
        f"- Context source: `{contexts_path}`",
        f"- Decision source: `{decisions_path}`",
        f"- Fill policy: decision on context N fills at next context close.",
        f"- Fee bps: `{cfg.fee_bps}`",
        f"- Slippage bps: `{cfg.slippage_bps}`",
        f"- Max exposure: `{cfg.max_exposure}`",
        "",
        "## Counts",
        "",
        f"- Decisions: `{artifacts.result.decision_count}`",
        f"- Orders: `{artifacts.result.order_count}`",
        f"- Fills: `{artifacts.result.fill_count}`",
        f"- Snapshots: `{len(artifacts.snapshots)}`",
        f"- Pending: `{artifacts.result.pending_count}`",
        f"- No action: `{artifacts.result.no_action_count}`",
        f"- Rejected: `{artifacts.result.rejected_count}`",
        "",
        "## Agent Equity",
        "",
    ]
    for agent in artifacts.result.agents:
        lines.append(f"- `{agent['agent_id']}` equity=`{agent['equity']}` cash=`{agent['cash']}` realized_pnl=`{agent['realized_pnl']}`")
    lines.extend(
        [
            "",
            "## Scope",
            "",
            "- Paper-only Signal Arena v1.",
            "- Local deterministic simulation only.",
            "- No broker, wallet, blockchain, API server, or live execution.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run deterministic paper round from fixture contexts and accepted decisions.")
    parser.add_argument("--context-source", choices=["fixture", "replay"], default="fixture")
    parser.add_argument("--contexts-path", default=None)
    parser.add_argument("--decisions-path", default=None)
    parser.add_argument("--output-suffix", default="")
    parser.add_argument("--contexts", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--decisions", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--ledger-dir", default=str(DEFAULT_LEDGER))
    parser.add_argument("--registry", default=str(DEFAULT_REGISTRY))
    parser.add_argument("--fee-bps", type=float, default=2.0)
    parser.add_argument("--slippage-bps", type=float, default=1.0)
    parser.add_argument("--starting-equity", type=float, default=10000.0)
    parser.add_argument("--max-exposure", type=float, default=0.50)
    parser.add_argument("--clamp-exposure", action="store_true", default=True)
    args = parser.parse_args()

    default_contexts = DEFAULT_CONTEXTS if args.context_source == "fixture" else DEFAULT_REPLAY_CONTEXTS
    default_decisions = DEFAULT_DECISIONS if args.context_source == "fixture" else DEFAULT_REPLAY_DECISIONS
    contexts_arg = args.contexts_path or args.contexts or str(default_contexts)
    decisions_arg = args.decisions_path or args.decisions or str(default_decisions)
    contexts_path = Path(contexts_arg)
    decisions_path = Path(decisions_arg)
    ledger_dir = Path(args.ledger_dir) if args.context_source == "fixture" else DEFAULT_REPLAY_LEDGER
    registry_path = Path(args.registry)
    cfg = PaperExecutionConfig(
        fee_bps=float(args.fee_bps),
        slippage_bps=float(args.slippage_bps),
        starting_equity=Decimal(str(args.starting_equity)),
        max_exposure=float(args.max_exposure),
        clamp_exposure=bool(args.clamp_exposure),
    )
    artifacts = run_paper_round(
        context_fixture_path=contexts_path,
        decisions_path=decisions_path,
        registry_path=registry_path if registry_path.exists() else None,
        config=cfg,
    )

    suffix = f"_{args.output_suffix}" if args.output_suffix else ""
    if args.context_source == "replay":
        suffix = "_replay" if not suffix else suffix
    orders_path = ledger_dir / f"orders{suffix}_v1.jsonl"
    fills_path = ledger_dir / f"fills{suffix}_v1.jsonl"
    snapshots_path = ledger_dir / f"account_snapshots{suffix}_v1.jsonl"
    result_name = "paper_round_result_v1.json" if args.context_source == "fixture" and not suffix else f"{suffix.strip('_')}_round_result_v1.json"
    report_name = "paper_round_report.md" if args.context_source == "fixture" and not suffix else f"{suffix.strip('_')}_round_report.md"
    result_path = ledger_dir / result_name
    report_path = ledger_dir / report_name
    round_summary_path = ROOT / "runtime" / "arena_rounds" / "round_summary_v1.json"
    ledger_dir.mkdir(parents=True, exist_ok=True)
    round_summary_path.parent.mkdir(parents=True, exist_ok=True)

    append_orders(orders_path, [order.model_dump(mode="json") for order in artifacts.orders])
    append_fills(fills_path, [fill.model_dump(mode="json") for fill in artifacts.fills])
    append_snapshots(snapshots_path, [snap.model_dump(mode="json") for snap in artifacts.snapshots])
    result_path.write_text(json.dumps(artifacts.result.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    report_path.write_text(_report_text(artifacts, contexts_path=contexts_path, decisions_path=decisions_path, cfg=cfg), encoding="utf-8")
    round_summary_path.write_text(
        json.dumps(
            {
                "schema_version": "agent_arena.round_summary.v1",
                "round_id": artifacts.result.round_id,
                "generated_from": {
                    "contexts": str(contexts_path),
                    "decisions": str(decisions_path),
                    "registry": str(registry_path) if registry_path.exists() else None,
                },
                "counts": {
                    "orders": len(artifacts.orders),
                    "fills": len(artifacts.fills),
                    "snapshots": len(artifacts.snapshots),
                    "agents": len(artifacts.result.agents),
                },
            },
            indent=2,
            ensure_ascii=True,
        )
        + "\n",
        encoding="utf-8",
    )

    print(
        json.dumps(
            {
                "status": "OK",
                "round_id": artifacts.result.round_id,
                "orders": len(artifacts.orders),
                "fills": len(artifacts.fills),
                "snapshots": len(artifacts.snapshots),
                "result": str(result_path),
                "round_summary": str(round_summary_path),
                "context_source": args.context_source,
                "orders_path": str(orders_path),
                "fills_path": str(fills_path),
                "snapshots_path": str(snapshots_path),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
