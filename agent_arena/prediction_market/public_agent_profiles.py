from __future__ import annotations

import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = ROOT / "artifacts" / "prediction_market"
PUBLIC_DIR = ARTIFACT_DIR / "public"
AGENTS_DIR = PUBLIC_DIR / "agents"

DEFAULT_SCORES_PATH = ARTIFACT_DIR / "prediction_tournament_scores_demo.json"
DEFAULT_LEADERBOARD_PATH = ARTIFACT_DIR / "prediction_tournament_leaderboard_demo.json"
DEFAULT_PROOF_BUNDLE_PATH = ARTIFACT_DIR / "proofs" / "prediction_tournament_proof_bundle.json"
DEFAULT_PUBLIC_SUMMARY_PATH = PUBLIC_DIR / "prediction_tournament_public_summary.json"
DEFAULT_AGGREGATE_PROFILES_PATH = AGENTS_DIR / "prediction_agent_profiles.json"

PUBLIC_DISCLAIMER = (
    "Local deterministic simulation only. No live trading, no financial advice, no real-money outcome."
)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Missing required agent public profile input artifact: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def _build_profile_markdown(profile: dict[str, Any]) -> str:
    return "\n".join(
        [
            f"# Prediction Agent Public Profile: {profile['agent_id']}",
            "",
            f"- Tournament: `{profile['tournament_id']}`",
            f"- Season: `{profile['season_id']}`",
            f"- Rank: `{profile['rank']}`",
            f"- Cumulative score: `{profile['cumulative_score']}`",
            f"- Accuracy: `{profile['accuracy']}`",
            f"- Participation count: `{profile['participation_count']}`",
            f"- Abstain count: `{profile['abstain_count']}`",
            f"- Current streak: `{profile['current_streak']}`",
            f"- Best streak: `{profile['best_streak']}`",
            f"- Consistency score: `{profile['consistency_score']}`",
            f"- Top 3 status: `{profile['top_3_status']}`",
            "",
            "## Proof",
            "",
            f"- Proof bundle hash: `{profile['proof_bundle_hash']}`",
            f"- Leaderboard hash: `{profile['leaderboard_hash']}`",
            f"- Generated at: `{profile['generated_at']}`",
            "",
            PUBLIC_DISCLAIMER,
            "",
        ]
    )


def build_prediction_agent_public_profiles(
    *,
    scores_path: Path = DEFAULT_SCORES_PATH,
    leaderboard_path: Path = DEFAULT_LEADERBOARD_PATH,
    proof_bundle_path: Path = DEFAULT_PROOF_BUNDLE_PATH,
    public_summary_path: Path = DEFAULT_PUBLIC_SUMMARY_PATH,
    aggregate_profiles_path: Path = DEFAULT_AGGREGATE_PROFILES_PATH,
) -> dict[str, Any]:
    _ = _read_json(scores_path)
    leaderboard_payload = _read_json(leaderboard_path)
    proof_bundle_payload = _read_json(proof_bundle_path)
    public_summary_payload = _read_json(public_summary_path)

    leaderboard_rows = sorted(list(leaderboard_payload["cumulative_leaderboard"]), key=lambda row: int(row["rank"]))
    public_summary = dict(public_summary_payload)
    manifest = dict(proof_bundle_payload["manifest"])

    if public_summary["proof_bundle_hash"] != proof_bundle_payload["bundle_hash"]:
        raise ValueError("Public summary proof_bundle_hash mismatch against proof bundle")
    if public_summary["leaderboard_hash"] != manifest["leaderboard_hash"]:
        raise ValueError("Public summary leaderboard_hash mismatch against proof bundle manifest")
    if public_summary["summary_hash"] != manifest["tournament_summary_hash"]:
        raise ValueError("Public summary summary_hash mismatch against proof bundle manifest")

    generated_at = str(public_summary["generated_at"])

    profiles: list[dict[str, Any]] = []
    json_paths: dict[str, str] = {}
    md_paths: dict[str, str] = {}

    for row in leaderboard_rows:
        agent_id = str(row["agent_id"])
        profile = {
            "schema_version": "agent_arena.prediction_agent_public_profile.v1",
            "agent_id": agent_id,
            "tournament_id": row["tournament_id"],
            "season_id": row["season_id"],
            "rank": row["rank"],
            "cumulative_score": row["cumulative_score"],
            "accuracy": row["cumulative_accuracy"],
            "participation_count": row["participation_count"],
            "abstain_count": row["abstain_count"],
            "current_streak": row["streak_current"],
            "best_streak": row["streak_best"],
            "consistency_score": row.get("consistency_score"),
            "top_3_status": int(row["rank"]) <= 3,
            "proof_bundle_hash": public_summary["proof_bundle_hash"],
            "leaderboard_hash": public_summary["leaderboard_hash"],
            "generated_at": generated_at,
            "disclaimer": PUBLIC_DISCLAIMER,
        }
        profiles.append(profile)

        json_path = AGENTS_DIR / f"{agent_id}_profile.json"
        md_path = AGENTS_DIR / f"{agent_id}_profile.md"
        _write_json(json_path, profile)
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(_build_profile_markdown(profile), encoding="utf-8")

        json_paths[agent_id] = str(json_path)
        md_paths[agent_id] = str(md_path)

    aggregate = {
        "schema_version": "agent_arena.prediction_agent_public_profiles.v1",
        "tournament_id": public_summary["tournament_id"],
        "season_id": public_summary["season_id"],
        "generated_at": generated_at,
        "proof_bundle_hash": public_summary["proof_bundle_hash"],
        "leaderboard_hash": public_summary["leaderboard_hash"],
        "summary_hash": public_summary["summary_hash"],
        "profiles": profiles,
        "disclaimer": PUBLIC_DISCLAIMER,
    }
    _write_json(aggregate_profiles_path, aggregate)

    return {
        "schema_version": "agent_arena.prediction_agent_public_profiles_export_result.v1",
        "aggregate": aggregate,
        "paths": {
            "aggregate_profiles_path": str(aggregate_profiles_path),
            "agent_json_paths": json_paths,
            "agent_md_paths": md_paths,
        },
    }
