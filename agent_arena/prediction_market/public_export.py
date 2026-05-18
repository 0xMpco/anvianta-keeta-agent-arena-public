from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agent_arena.kernel.artifact_hashing import canonical_json_hash


ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = ROOT / "artifacts" / "prediction_market"
PUBLIC_DIR = ARTIFACT_DIR / "public"

DEFAULT_SUMMARY_PATH = ARTIFACT_DIR / "prediction_tournament_summary_demo.json"
DEFAULT_LEADERBOARD_PATH = ARTIFACT_DIR / "prediction_tournament_leaderboard_demo.json"
DEFAULT_PROOF_BUNDLE_PATH = ARTIFACT_DIR / "proofs" / "prediction_tournament_proof_bundle.json"

DEFAULT_PUBLIC_SUMMARY_PATH = PUBLIC_DIR / "prediction_tournament_public_summary.json"
DEFAULT_PUBLIC_CARD_PATH = PUBLIC_DIR / "prediction_tournament_public_card.md"
DEFAULT_PUBLIC_LEADERBOARD_PATH = PUBLIC_DIR / "prediction_tournament_public_leaderboard.json"

PUBLIC_DISCLAIMER = (
    "Local deterministic simulation only. No live trading, no financial advice, no real-money outcome."
)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Missing required public export input artifact: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def _build_public_card(*, summary: dict[str, Any], top3: list[dict[str, Any]], generated_at: str) -> str:
    lines = [
        "# Prediction Tournament Public Share Card",
        "",
        f"- Tournament: `{summary['tournament_id']}`",
        f"- Season: `{summary['season_id']}`",
        f"- Rounds: `{summary['total_rounds']}`",
        f"- Markets: `{summary['total_markets']}`",
        f"- Agents: `{summary['total_agents']}`",
        f"- Top agent: `{summary['top_agent_id']}` (score `{summary['top_agent_score']}`, accuracy `{summary['top_agent_accuracy']}`)",
        f"- Top consistency agent: `{summary['top_consistency_agent_id']}`",
        "",
        "## Leaderboard Top 3",
        "",
        "| Rank | Agent | Score | Accuracy |",
        "| --- | --- | ---: | ---: |",
    ]
    for row in top3:
        lines.append(
            f"| {row['rank']} | {row['agent_id']} | {row['cumulative_score']} | {row['cumulative_accuracy']} |"
        )

    lines.extend(
        [
            "",
            "## Proof",
            "",
            f"- Proof bundle hash: `{summary['proof_bundle_hash']}`",
            f"- Leaderboard hash: `{summary['leaderboard_hash']}`",
            f"- Summary hash: `{summary['summary_hash']}`",
            f"- Generated at: `{generated_at}`",
            "",
            f"{PUBLIC_DISCLAIMER}",
            "",
        ]
    )
    return "\n".join(lines)


def build_prediction_tournament_public_export(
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

    summary = dict(summary_payload["summary"])
    leaderboard_rows = list(leaderboard_payload["cumulative_leaderboard"])
    manifest = dict(proof_bundle_payload["manifest"])

    expected_leaderboard_hash = canonical_json_hash(leaderboard_rows)
    expected_summary_hash = canonical_json_hash(summary)

    if manifest.get("leaderboard_hash") != expected_leaderboard_hash:
        raise ValueError("Proof bundle leaderboard_hash mismatch against leaderboard artifact")
    if manifest.get("tournament_summary_hash") != expected_summary_hash:
        raise ValueError("Proof bundle tournament_summary_hash mismatch against summary artifact")

    ranked_rows = sorted(leaderboard_rows, key=lambda row: int(row["rank"]))
    top3 = ranked_rows[:3]
    top = ranked_rows[0] if ranked_rows else {
        "agent_id": "none",
        "cumulative_score": 0.0,
        "cumulative_accuracy": 0.0,
    }

    generated_at = str(summary_payload["generated_at"])
    public_summary = {
        "schema_version": "agent_arena.prediction_tournament_public_summary.v1",
        "tournament_id": summary["tournament_id"],
        "season_id": summary["season_id"],
        "total_rounds": summary["round_count"],
        "total_markets": summary["market_count"],
        "total_agents": len(leaderboard_rows),
        "top_agent_id": top["agent_id"],
        "top_agent_score": top["cumulative_score"],
        "top_agent_accuracy": top["cumulative_accuracy"],
        "top_consistency_agent_id": summary["top_consistency_agent_id"],
        "leaderboard_top_3": [
            {
                "rank": row["rank"],
                "agent_id": row["agent_id"],
                "cumulative_score": row["cumulative_score"],
                "cumulative_accuracy": row["cumulative_accuracy"],
            }
            for row in top3
        ],
        "proof_bundle_hash": proof_bundle_payload["bundle_hash"],
        "leaderboard_hash": expected_leaderboard_hash,
        "summary_hash": expected_summary_hash,
        "generated_at": generated_at,
        "disclaimer": PUBLIC_DISCLAIMER,
    }

    public_leaderboard = {
        "schema_version": "agent_arena.prediction_tournament_public_leaderboard.v1",
        "tournament_id": summary["tournament_id"],
        "season_id": summary["season_id"],
        "generated_at": generated_at,
        "top_3": [
            {
                "rank": row["rank"],
                "agent_id": row["agent_id"],
                "cumulative_score": row["cumulative_score"],
                "cumulative_accuracy": row["cumulative_accuracy"],
                "consistency_score": row["consistency_score"],
            }
            for row in top3
        ],
        "proof_bundle_hash": proof_bundle_payload["bundle_hash"],
        "leaderboard_hash": expected_leaderboard_hash,
        "summary_hash": expected_summary_hash,
        "disclaimer": PUBLIC_DISCLAIMER,
    }

    public_card_md = _build_public_card(summary=public_summary, top3=public_summary["leaderboard_top_3"], generated_at=generated_at)

    _write_json(public_summary_path, public_summary)
    _write_json(public_leaderboard_path, public_leaderboard)
    public_card_path.parent.mkdir(parents=True, exist_ok=True)
    public_card_path.write_text(public_card_md, encoding="utf-8")

    return {
        "schema_version": "agent_arena.prediction_tournament_public_export_result.v1",
        "public_summary": public_summary,
        "public_leaderboard": public_leaderboard,
        "public_card_markdown": public_card_md,
        "paths": {
            "public_summary_path": str(public_summary_path),
            "public_card_path": str(public_card_path),
            "public_leaderboard_path": str(public_leaderboard_path),
        },
    }
