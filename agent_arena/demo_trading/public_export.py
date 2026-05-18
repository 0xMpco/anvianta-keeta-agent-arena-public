from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agent_arena.kernel.artifact_hashing import canonical_json_hash


ROOT = Path(__file__).resolve().parents[2]
TOURNAMENT_DIR = ROOT / "artifacts" / "demo_trading" / "tournament"
PUBLIC_DIR = TOURNAMENT_DIR / "public"

DEFAULT_SUMMARY_PATH = TOURNAMENT_DIR / "demo_trading_tournament_summary.json"
DEFAULT_LEADERBOARD_PATH = TOURNAMENT_DIR / "demo_trading_tournament_leaderboard.json"
DEFAULT_PROOF_BUNDLE_PATH = TOURNAMENT_DIR / "proofs" / "demo_trading_tournament_proof_bundle.json"

DEFAULT_PUBLIC_SUMMARY_PATH = PUBLIC_DIR / "demo_trading_public_summary.json"
DEFAULT_PUBLIC_CARD_PATH = PUBLIC_DIR / "demo_trading_public_card.md"
DEFAULT_PUBLIC_LEADERBOARD_PATH = PUBLIC_DIR / "demo_trading_public_leaderboard.json"

PUBLIC_DISCLAIMER = (
    "Local deterministic simulation only. No live trading, no financial advice, no real-money outcome."
)


def _read_json(path: Path) -> dict[str, Any] | list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Missing required demo trading public export input artifact: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def _build_public_card(*, summary: dict[str, Any], top3: list[dict[str, Any]]) -> str:
    lines = [
        "# Demo Trading Tournament Public Share Card",
        "",
        f"- Project: `{summary['project']}`",
        f"- Module: `{summary['module']}`",
        f"- Tournament: `{summary['tournament_id']}`",
        f"- Season: `{summary['season_id']}`",
        f"- Total rounds: `{summary['total_rounds']}`",
        f"- Total agents: `{summary['total_agents']}`",
        f"- Top agent: `{summary['top_agent_id']}`",
        f"- Top agent score: `{summary['top_agent_score']}`",
        f"- Top agent final equity: `{summary['top_agent_final_equity']}`",
        f"- Top agent realized PnL: `{summary['top_agent_realized_pnl']}`",
        f"- Top consistency agent: `{summary['top_consistency_agent_id']}`",
        "",
        "## Leaderboard Top 3",
        "",
        "| Rank | Agent | Score | Final Equity | Realized PnL |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for row in top3:
        lines.append(
            f"| {row['rank']} | {row['agent_id']} | {row['cumulative_score']} | "
            f"{row['cumulative_final_equity']} | {row['cumulative_realized_pnl']} |"
        )
    lines.extend(
        [
            "",
            "## Proof",
            "",
            f"- Proof bundle hash: `{summary['proof_bundle_hash']}`",
            f"- Leaderboard hash: `{summary['leaderboard_hash']}`",
            f"- Summary hash: `{summary['summary_hash']}`",
            f"- Result chain hash: `{summary['result_chain_hash']}`",
            f"- Final result hash: `{summary['final_result_hash']}`",
            f"- Generated at: `{summary['generated_at']}`",
            "",
            PUBLIC_DISCLAIMER,
            "",
        ]
    )
    return "\n".join(lines)


def build_demo_trading_public_export(
    *,
    summary_path: Path = DEFAULT_SUMMARY_PATH,
    leaderboard_path: Path = DEFAULT_LEADERBOARD_PATH,
    proof_bundle_path: Path = DEFAULT_PROOF_BUNDLE_PATH,
    public_summary_path: Path = DEFAULT_PUBLIC_SUMMARY_PATH,
    public_card_path: Path = DEFAULT_PUBLIC_CARD_PATH,
    public_leaderboard_path: Path = DEFAULT_PUBLIC_LEADERBOARD_PATH,
) -> dict[str, Any]:
    summary_payload = _read_json(summary_path)
    leaderboard_payload = _read_json(leaderboard_path)
    proof_bundle_payload = _read_json(proof_bundle_path)

    if not isinstance(summary_payload, dict):
        raise ValueError("Summary artifact must be a JSON object")
    if not isinstance(leaderboard_payload, list):
        raise ValueError("Leaderboard artifact must be a JSON list")
    if not isinstance(proof_bundle_payload, dict):
        raise ValueError("Proof bundle artifact must be a JSON object")

    summary = dict(summary_payload)
    leaderboard_rows = list(leaderboard_payload)
    proof_bundle = dict(proof_bundle_payload)
    manifest = dict(proof_bundle["manifest"])

    expected_leaderboard_hash = canonical_json_hash(leaderboard_rows)
    expected_summary_hash = canonical_json_hash(summary)

    if manifest.get("leaderboard_hash") != expected_leaderboard_hash:
        raise ValueError("Proof bundle leaderboard_hash mismatch against leaderboard artifact")
    if manifest.get("summary_hash") != expected_summary_hash:
        raise ValueError("Proof bundle summary_hash mismatch against summary artifact")

    ranked_rows = sorted(leaderboard_rows, key=lambda row: int(row["rank"]))
    top3 = ranked_rows[:3]
    top = ranked_rows[0] if ranked_rows else {
        "agent_id": "none",
        "cumulative_score": "0",
        "cumulative_final_equity": "0",
        "cumulative_realized_pnl": "0",
        "consistency_score": "0",
    }
    top_consistency = (
        max(ranked_rows, key=lambda row: float(row.get("consistency_score", 0.0))) if ranked_rows else None
    )

    generated_at = str(summary["generated_at"])
    public_summary = {
        "schema_version": "agent_arena.demo_trading_public_summary.v1",
        "project": "ANVIANTA",
        "module": "demo_trading",
        "tournament_id": summary["tournament_id"],
        "season_id": manifest["season_id"],
        "total_rounds": summary["rounds_processed"],
        "total_agents": summary["agent_count"],
        "top_agent_id": top["agent_id"],
        "top_agent_score": top["cumulative_score"],
        "top_agent_final_equity": top["cumulative_final_equity"],
        "top_agent_realized_pnl": top["cumulative_realized_pnl"],
        "top_consistency_agent_id": top_consistency["agent_id"] if top_consistency is not None else None,
        "leaderboard_top_3": [
            {
                "rank": row["rank"],
                "agent_id": row["agent_id"],
                "cumulative_score": row["cumulative_score"],
                "cumulative_final_equity": row["cumulative_final_equity"],
                "cumulative_realized_pnl": row["cumulative_realized_pnl"],
                "consistency_score": row["consistency_score"],
            }
            for row in top3
        ],
        "proof_bundle_hash": proof_bundle["bundle_hash"],
        "leaderboard_hash": expected_leaderboard_hash,
        "summary_hash": expected_summary_hash,
        "result_chain_hash": manifest["result_chain_hash"],
        "final_result_hash": manifest["final_result_hash"],
        "generated_at": generated_at,
        "disclaimer": PUBLIC_DISCLAIMER,
    }

    public_leaderboard = {
        "schema_version": "agent_arena.demo_trading_public_leaderboard.v1",
        "project": "ANVIANTA",
        "module": "demo_trading",
        "tournament_id": summary["tournament_id"],
        "season_id": manifest["season_id"],
        "generated_at": generated_at,
        "top_3": public_summary["leaderboard_top_3"],
        "proof_bundle_hash": proof_bundle["bundle_hash"],
        "leaderboard_hash": expected_leaderboard_hash,
        "summary_hash": expected_summary_hash,
        "result_chain_hash": manifest["result_chain_hash"],
        "final_result_hash": manifest["final_result_hash"],
        "disclaimer": PUBLIC_DISCLAIMER,
    }

    public_card_md = _build_public_card(summary=public_summary, top3=public_summary["leaderboard_top_3"])

    _write_json(public_summary_path, public_summary)
    _write_json(public_leaderboard_path, public_leaderboard)
    public_card_path.parent.mkdir(parents=True, exist_ok=True)
    public_card_path.write_text(public_card_md, encoding="utf-8")

    return {
        "schema_version": "agent_arena.demo_trading_public_export_result.v1",
        "public_summary": public_summary,
        "public_leaderboard": public_leaderboard,
        "public_card_markdown": public_card_md,
        "paths": {
            "public_summary_path": str(public_summary_path),
            "public_card_path": str(public_card_path),
            "public_leaderboard_path": str(public_leaderboard_path),
        },
    }
