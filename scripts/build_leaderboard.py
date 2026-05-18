from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_arena.kernel.leaderboard import build_leaderboard


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "runtime" / "agents" / "agents_v1.json"
DEFAULT_PAPER_RESULT = ROOT / "runtime" / "paper_ledger" / "paper_round_result_v1.json"
DEFAULT_REPLAY_RESULT = ROOT / "runtime" / "replay_runs" / "replay_round_result_v1.json"
DEFAULT_SNAPSHOTS = ROOT / "runtime" / "paper_ledger" / "account_snapshots_v1.jsonl"
DEFAULT_REPLAY_SNAPSHOTS = ROOT / "runtime" / "replay_runs" / "account_snapshots_replay_v1.jsonl"
DEFAULT_ORDERS = ROOT / "runtime" / "paper_ledger" / "orders_v1.jsonl"
DEFAULT_REPLAY_ORDERS = ROOT / "runtime" / "replay_runs" / "orders_replay_v1.jsonl"
DEFAULT_FILLS = ROOT / "runtime" / "paper_ledger" / "fills_v1.jsonl"
DEFAULT_REPLAY_FILLS = ROOT / "runtime" / "replay_runs" / "fills_replay_v1.jsonl"
DEFAULT_OUT_JSON = ROOT / "runtime" / "leaderboard" / "leaderboard_v1.json"
DEFAULT_OUT_MD = ROOT / "runtime" / "leaderboard" / "leaderboard_report.md"
DEFAULT_REPLAY_OUT_JSON = ROOT / "runtime" / "replay_runs" / "replay_leaderboard_v1.json"
DEFAULT_REPLAY_OUT_MD = ROOT / "runtime" / "replay_runs" / "replay_leaderboard_report.md"


def _report(payload: dict) -> str:
    rows = payload.get("rows") or []
    lines = [
        "# Leaderboard Report (v0)",
        "",
        f"- Generated at: `{payload.get('generated_at')}`",
        f"- Round ID: `{payload.get('round_id')}`",
        f"- Scoring version: `{payload.get('scoring_version')}`",
        f"- Formula: `{payload.get('scoring_formula')}`",
        f"- Risk violation penalty: `{payload.get('risk_violation_penalty_per_count')}`",
        "",
        "## Ranking",
        "",
    ]
    if not rows:
        lines.append("- No ranked rows.")
    for row in rows:
        lines.append(
            f"- #{row['rank']} `{row['agent_id']}` score=`{row['score']:.6f}` activity_adjusted_score=`{row.get('activity_adjusted_score', row['score']):.6f}` "
            f"net_pnl_pct=`{row['net_pnl_pct']:.6f}` max_dd_pct=`{row['max_drawdown_pct']:.6f}` "
            f"equity=`{row['final_equity']:.6f}` fills=`{row['fill_count']}` no_trade_rate=`{row.get('no_trade_rate', 0.0):.3f}` "
            f"labels=`{','.join(row.get('activity_labels', [])) or 'NONE'}`"
        )
    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- This is leaderboard scoring v0 for Signal Arena v1 only.",
            "- Score does not represent final reputation policy.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build local deterministic leaderboard from paper ledger outputs.")
    parser.add_argument("--mode", choices=["fixture", "replay"], default="fixture")
    parser.add_argument("--registry", default=str(DEFAULT_REGISTRY))
    parser.add_argument("--paper-result-path", default=None)
    parser.add_argument("--snapshots-path", default=None)
    parser.add_argument("--orders-path", default=None)
    parser.add_argument("--fills-path", default=None)
    parser.add_argument("--output-json", default=None)
    parser.add_argument("--output-md", default=None)
    parser.add_argument("--paper-round-result", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--snapshots", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--orders", default=None, help=argparse.SUPPRESS)
    parser.add_argument("--fills", default=None, help=argparse.SUPPRESS)
    args = parser.parse_args()

    default_result = DEFAULT_PAPER_RESULT if args.mode == "fixture" else DEFAULT_REPLAY_RESULT
    default_snapshots = DEFAULT_SNAPSHOTS if args.mode == "fixture" else DEFAULT_REPLAY_SNAPSHOTS
    default_orders = DEFAULT_ORDERS if args.mode == "fixture" else DEFAULT_REPLAY_ORDERS
    default_fills = DEFAULT_FILLS if args.mode == "fixture" else DEFAULT_REPLAY_FILLS
    default_out_json = DEFAULT_OUT_JSON if args.mode == "fixture" else DEFAULT_REPLAY_OUT_JSON
    default_out_md = DEFAULT_OUT_MD if args.mode == "fixture" else DEFAULT_REPLAY_OUT_MD

    payload = build_leaderboard(
        registry_path=Path(args.registry),
        paper_round_result_path=Path(args.paper_result_path or args.paper_round_result or str(default_result)),
        snapshots_path=Path(args.snapshots_path or args.snapshots or str(default_snapshots)),
        orders_path=Path(args.orders_path or args.orders or str(default_orders)),
        fills_path=Path(args.fills_path or args.fills or str(default_fills)),
    )
    out_json = Path(args.output_json or str(default_out_json))
    out_md = Path(args.output_md or str(default_out_md))
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(_report(payload), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "OK",
                "rows": len(payload.get("rows") or []),
                "mode": args.mode,
                "output_json": str(out_json),
                "output_md": str(out_md),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
