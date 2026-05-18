from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_arena.storage.jsonl_store import read_jsonl


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "runtime" / "demo"
OUT_JSON = OUT_DIR / "full_demo_result_v1.json"
OUT_MD = OUT_DIR / "full_demo_report.md"

REPLAY_WINDOW_PATH = ROOT / "runtime" / "contexts" / "replay_window_v1.jsonl"
REPLAY_METADATA_PATH = ROOT / "runtime" / "contexts" / "replay_window_metadata_v1.json"
REPLAY_DECISIONS_PATH = ROOT / "runtime" / "decisions" / "replay_decisions_v1.jsonl"
REPLAY_ORDERS_PATH = ROOT / "runtime" / "replay_runs" / "orders_replay_v1.jsonl"
REPLAY_FILLS_PATH = ROOT / "runtime" / "replay_runs" / "fills_replay_v1.jsonl"
REPLAY_SNAPSHOTS_PATH = ROOT / "runtime" / "replay_runs" / "account_snapshots_replay_v1.jsonl"
REPLAY_ROUND_RESULT_PATH = ROOT / "runtime" / "replay_runs" / "replay_round_result_v1.json"
REPLAY_LEADERBOARD_PATH = ROOT / "runtime" / "replay_runs" / "replay_leaderboard_v1.json"
MANIFEST_PATH = ROOT / "runtime" / "arena_rounds" / "round_manifest_v1.json"
CHAIN_VALIDATION_PATH = ROOT / "runtime" / "arena_rounds" / "manifest_chain_validation_v1.json"
KEETA_ANCHOR_PATH = ROOT / "runtime" / "keeta" / "keeta_anchor_event_v1.json"
TOKEN_SPEC_PATH = ROOT / "runtime" / "token" / "token_utility_spec_v1.json"
TOURNAMENT_PREVIEW_PATH = ROOT / "runtime" / "tournaments" / "tournament_preview_v1.json"
REPUTATION_PATH = ROOT / "runtime" / "reputation" / "agent_reputation_profiles_v1.json"
DASHBOARD_STATE_PATH = ROOT / "runtime" / "dashboard" / "dashboard_state_v1.json"

DISCLAIMERS = [
    "no live trading",
    "no blockchain write",
    "no token launch",
    "local prototype only",
]


def _run_cmd(cmd: list[str], *, cwd: Path) -> dict[str, Any]:
    done = subprocess.run(cmd, cwd=str(cwd), check=True, capture_output=True, text=True)
    payload: dict[str, Any]
    try:
        payload = json.loads(done.stdout.strip() or "{}")
    except json.JSONDecodeError:
        payload = {"raw_stdout": done.stdout.strip()}
    payload["command"] = " ".join(cmd)
    return payload


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _line_count(path: Path) -> int:
    if not path.exists():
        return 0
    return len(read_jsonl(path))


def _build_report(result: dict[str, Any]) -> str:
    summary = result["summary"]
    lines = [
        "# Full Demo Report",
        "",
        f"- Project: `{summary['project_name']}`",
        f"- Tagline: `{summary['tagline']}`",
        f"- Replay rows: `{summary['replay_rows']}`",
        f"- Replay decisions: `{summary['replay_decisions']}`",
        f"- Replay fills: `{summary['replay_fills']}`",
        f"- Leaderboard top agent: `{summary['leaderboard_top_agent']}`",
        f"- Manifest hash: `{summary['manifest_hash']}`",
        f"- Manifest chain status: `{summary['manifest_chain_status']}`",
        f"- Keeta anchor payload hash: `{summary['keeta_anchor_payload_hash']}`",
        f"- ANVI status: `{summary['anvi_status']}`",
        f"- Tournament tiers: `{', '.join(summary['tournament_tiers'])}`",
        f"- Reputation profiles count: `{summary['reputation_profiles_count']}`",
        f"- Dashboard state path: `{summary['dashboard_state_path']}`",
        f"- API endpoint path: `{summary['api_endpoint_path']}`",
        "",
        "## Disclaimers",
        "",
    ]
    for row in result["disclaimers"]:
        lines.append(f"- {row}")
    lines.extend(
        [
            "",
            "## Scope",
            "",
            "- Deterministic, local-only demo orchestration.",
            "- Trading Core used read-only via replay window builder input.",
            "- No broker/order/wallet execution paths and no blockchain submission.",
        ]
    )
    return "\n".join(lines) + "\n"


def run_full_demo(*, rows: int = 100, start_index: int = 0, symbol: str = "BTCUSDT", decision_rows: int | None = None) -> dict[str, Any]:
    decision_rows = rows if decision_rows is None else max(1, int(decision_rows))
    rows = max(1, int(rows))

    steps: dict[str, dict[str, Any]] = {}
    steps["build_replay_window"] = _run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.build_replay_window",
            "--rows",
            str(rows),
            "--start-index",
            str(int(start_index)),
            "--symbol",
            str(symbol),
        ],
        cwd=ROOT,
    )
    steps["submit_replay_sample_decisions"] = _run_cmd(
        [sys.executable, "-m", "scripts.submit_replay_sample_decisions", "--rows", str(decision_rows)],
        cwd=ROOT,
    )
    steps["run_replay_paper_round"] = _run_cmd(
        [sys.executable, "-m", "scripts.run_paper_round", "--context-source", "replay"],
        cwd=ROOT,
    )
    steps["build_replay_leaderboard"] = _run_cmd(
        [sys.executable, "-m", "scripts.build_leaderboard", "--mode", "replay"],
        cwd=ROOT,
    )
    steps["build_round_manifest"] = _run_cmd(
        [
            sys.executable,
            "-m",
            "scripts.build_round_manifest",
            "--contexts",
            str(REPLAY_WINDOW_PATH),
            "--decisions",
            str(REPLAY_DECISIONS_PATH),
            "--orders",
            str(REPLAY_ORDERS_PATH),
            "--fills",
            str(REPLAY_FILLS_PATH),
            "--snapshots",
            str(REPLAY_SNAPSHOTS_PATH),
            "--leaderboard",
            str(REPLAY_LEADERBOARD_PATH),
            "--paper-round-result",
            str(REPLAY_ROUND_RESULT_PATH),
        ],
        cwd=ROOT,
    )
    steps["validate_manifest_chain"] = _run_cmd([sys.executable, "-m", "scripts.validate_manifest_chain"], cwd=ROOT)
    steps["build_keeta_anchor_event"] = _run_cmd([sys.executable, "-m", "scripts.build_keeta_anchor_event"], cwd=ROOT)
    steps["build_token_utility_spec"] = _run_cmd([sys.executable, "-m", "scripts.build_token_utility_spec"], cwd=ROOT)
    steps["build_tournament_preview"] = _run_cmd([sys.executable, "-m", "scripts.build_tournament_preview"], cwd=ROOT)
    steps["build_reputation_profiles"] = _run_cmd([sys.executable, "-m", "scripts.build_reputation_profiles"], cwd=ROOT)
    steps["build_dashboard_state"] = _run_cmd([sys.executable, "-m", "scripts.build_dashboard_state"], cwd=ROOT)

    replay_meta = _read_json(REPLAY_METADATA_PATH)
    replay_lb = _read_json(REPLAY_LEADERBOARD_PATH)
    manifest = _read_json(MANIFEST_PATH)
    chain = _read_json(CHAIN_VALIDATION_PATH)
    keeta = _read_json(KEETA_ANCHOR_PATH)
    token = _read_json(TOKEN_SPEC_PATH)
    tournaments = _read_json(TOURNAMENT_PREVIEW_PATH)
    reputation = _read_json(REPUTATION_PATH)

    leaderboard_rows = replay_lb.get("rows") or []
    top = leaderboard_rows[0] if leaderboard_rows else {}
    tournament_tiers = [str(t.get("tier")) for t in (tournaments.get("tiers") or []) if t.get("tier")]

    summary = {
        "project_name": "ANVIANTA",
        "tagline": "The Autonomous Agent Arena",
        "replay_rows": int(replay_meta.get("row_count_written", 0)),
        "replay_decisions": _line_count(REPLAY_DECISIONS_PATH),
        "replay_fills": _line_count(REPLAY_FILLS_PATH),
        "leaderboard_top_agent": top.get("agent_id"),
        "manifest_hash": manifest.get("round_manifest_hash"),
        "manifest_chain_status": chain.get("status"),
        "keeta_anchor_payload_hash": keeta.get("payload_hash"),
        "anvi_status": token.get("status"),
        "tournament_tiers": tournament_tiers,
        "reputation_profiles_count": len(reputation.get("profiles") or []),
        "dashboard_state_path": str(DASHBOARD_STATE_PATH),
        "api_endpoint_path": "/demo/full-demo-result/latest",
    }

    result = {
        "schema_version": "agent_arena.full_demo_result.v1",
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "status": "OK",
        "inputs": {
            "rows": rows,
            "decision_rows": decision_rows,
            "start_index": int(start_index),
            "symbol": str(symbol),
        },
        "summary": summary,
        "steps": steps,
        "artifacts": {
            "result_json": str(OUT_JSON),
            "report_md": str(OUT_MD),
            "replay_window": str(REPLAY_WINDOW_PATH),
            "replay_leaderboard": str(REPLAY_LEADERBOARD_PATH),
            "round_manifest": str(MANIFEST_PATH),
            "keeta_anchor_event": str(KEETA_ANCHOR_PATH),
            "token_utility_spec": str(TOKEN_SPEC_PATH),
            "tournament_preview": str(TOURNAMENT_PREVIEW_PATH),
            "reputation_profiles": str(REPUTATION_PATH),
            "dashboard_state": str(DASHBOARD_STATE_PATH),
        },
        "api": {
            "run": "/demo/run-full-demo",
            "latest": "/demo/full-demo-result/latest",
        },
        "safety_guards": {
            "no_live_trading": True,
            "no_blockchain_write": True,
            "no_token_launch": True,
            "no_wallet_or_private_keys": True,
            "local_prototype_only": True,
        },
        "disclaimers": DISCLAIMERS,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    OUT_MD.write_text(_build_report(result), encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Run full deterministic local ANVIANTA demo flow end-to-end.")
    parser.add_argument("--rows", type=int, default=100)
    parser.add_argument("--decision-rows", type=int, default=None)
    parser.add_argument("--start-index", type=int, default=0)
    parser.add_argument("--symbol", default="BTCUSDT")
    args = parser.parse_args()

    payload = run_full_demo(
        rows=int(args.rows),
        decision_rows=args.decision_rows,
        start_index=int(args.start_index),
        symbol=str(args.symbol),
    )
    print(
        json.dumps(
            {
                "status": payload["status"],
                "result_json": str(OUT_JSON),
                "report_md": str(OUT_MD),
                "top_leaderboard_agent": payload["summary"]["leaderboard_top_agent"],
                "manifest_hash": payload["summary"]["manifest_hash"],
                "keeta_anchor_payload_hash": payload["summary"]["keeta_anchor_payload_hash"],
                "manifest_chain_status": payload["summary"]["manifest_chain_status"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
