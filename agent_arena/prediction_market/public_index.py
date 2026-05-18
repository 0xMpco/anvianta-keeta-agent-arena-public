from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from typing import Any

from agent_arena.kernel.artifact_hashing import canonical_json_hash


ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = ROOT / "artifacts" / "prediction_market"
PUBLIC_DIR = ARTIFACT_DIR / "public"
PROOF_DIR = ARTIFACT_DIR / "proofs"

DEFAULT_PUBLIC_SUMMARY_PATH = PUBLIC_DIR / "prediction_tournament_public_summary.json"
DEFAULT_PUBLIC_CARD_PATH = PUBLIC_DIR / "prediction_tournament_public_card.md"
DEFAULT_PUBLIC_LEADERBOARD_PATH = PUBLIC_DIR / "prediction_tournament_public_leaderboard.json"
DEFAULT_PUBLIC_AGENT_PROFILES_PATH = PUBLIC_DIR / "agents" / "prediction_agent_profiles.json"
DEFAULT_PROOF_BUNDLE_PATH = PROOF_DIR / "prediction_tournament_proof_bundle.json"

DEFAULT_PUBLIC_INDEX_JSON_PATH = PUBLIC_DIR / "index.json"
DEFAULT_PUBLIC_INDEX_MD_PATH = PUBLIC_DIR / "index.md"

REL_PUBLIC_SUMMARY_PATH = "artifacts/prediction_market/public/prediction_tournament_public_summary.json"
REL_PUBLIC_CARD_PATH = "artifacts/prediction_market/public/prediction_tournament_public_card.md"
REL_PUBLIC_LEADERBOARD_PATH = "artifacts/prediction_market/public/prediction_tournament_public_leaderboard.json"
REL_PUBLIC_AGENT_PROFILES_PATH = "artifacts/prediction_market/public/agents/prediction_agent_profiles.json"
REL_PROOF_BUNDLE_PATH = "artifacts/prediction_market/proofs/prediction_tournament_proof_bundle.json"
REL_PUBLIC_INDEX_JSON_PATH = "artifacts/prediction_market/public/index.json"
REL_PUBLIC_INDEX_MD_PATH = "artifacts/prediction_market/public/index.md"

DISCLAIMERS = [
    "local deterministic simulation only",
    "no live trading",
    "no financial advice",
    "no real-money outcome",
    "proof export is local/off-chain unless explicitly anchored later",
]


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Missing required prediction public index input artifact: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def _is_public_safe_relative_path(path: str) -> bool:
    p = PurePosixPath(path)
    if p.is_absolute() or not str(p):
        return False
    if ".." in p.parts:
        return False
    if "\\" in path:
        return False
    if len(path) >= 2 and path[1] == ":":
        return False
    return True


def _build_public_artifact_refs() -> dict[str, str]:
    refs = {
        "public_summary_json": REL_PUBLIC_SUMMARY_PATH,
        "public_card_md": REL_PUBLIC_CARD_PATH,
        "public_leaderboard_json": REL_PUBLIC_LEADERBOARD_PATH,
        "public_agent_profiles_json": REL_PUBLIC_AGENT_PROFILES_PATH,
        "proof_bundle_json": REL_PROOF_BUNDLE_PATH,
        "public_index_json": REL_PUBLIC_INDEX_JSON_PATH,
        "public_index_md": REL_PUBLIC_INDEX_MD_PATH,
    }
    if not all(_is_public_safe_relative_path(path) for path in refs.values()):
        raise ValueError("Public artifact refs must use relative public-safe paths only")
    return refs


def _build_index_markdown(index_payload: dict[str, Any]) -> str:
    top_3 = index_payload["top_3_agents"]
    refs = index_payload["public_artifact_refs"]
    lines = [
        "# ANVIANTA Prediction Market Public Index",
        "",
        f"- Project: `{index_payload['project']}`",
        f"- Module: `{index_payload['module']}`",
        f"- Tournament: `{index_payload['tournament_id']}`",
        f"- Season: `{index_payload['season_id']}`",
        f"- Generated at: `{index_payload['generated_at']}`",
        f"- Agent profile count: `{index_payload['agent_profile_count']}`",
        "",
        "## Summary",
        "",
        f"- Total rounds: `{index_payload['summary']['total_rounds']}`",
        f"- Total markets: `{index_payload['summary']['total_markets']}`",
        f"- Total agents: `{index_payload['summary']['total_agents']}`",
        f"- Top agent: `{index_payload['summary']['top_agent_id']}`",
        f"- Top consistency agent: `{index_payload['summary']['top_consistency_agent_id']}`",
        "",
        "## Top 3 Agents",
        "",
        "| Rank | Agent | Score | Accuracy |",
        "| --- | --- | ---: | ---: |",
    ]

    for row in top_3:
        lines.append(
            f"| {row['rank']} | {row['agent_id']} | {row['cumulative_score']} | {row['cumulative_accuracy']} |"
        )

    lines.extend(
        [
            "",
            "## Proof Hashes",
            "",
            f"- Proof bundle hash: `{index_payload['proof_bundle_hash']}`",
            f"- Leaderboard hash: `{index_payload['leaderboard_hash']}`",
            f"- Summary hash: `{index_payload['summary_hash']}`",
            "",
            "## Public Artifact References",
            "",
        ]
    )

    for key, path in refs.items():
        lines.append(f"- {key}: `{path}`")

    lines.extend(
        [
            "",
            "## Disclaimers",
            "",
        ]
    )
    lines.extend([f"- {item}" for item in index_payload["disclaimers"]])
    lines.append("")

    return "\n".join(lines)


def build_prediction_public_index(
    *,
    public_summary_path: Path = DEFAULT_PUBLIC_SUMMARY_PATH,
    public_card_path: Path = DEFAULT_PUBLIC_CARD_PATH,
    public_leaderboard_path: Path = DEFAULT_PUBLIC_LEADERBOARD_PATH,
    public_agent_profiles_path: Path = DEFAULT_PUBLIC_AGENT_PROFILES_PATH,
    proof_bundle_path: Path = DEFAULT_PROOF_BUNDLE_PATH,
    public_index_json_path: Path = DEFAULT_PUBLIC_INDEX_JSON_PATH,
    public_index_md_path: Path = DEFAULT_PUBLIC_INDEX_MD_PATH,
) -> dict[str, Any]:
    public_summary = _read_json(public_summary_path)
    _ = public_card_path.read_text(encoding="utf-8")
    public_leaderboard = _read_json(public_leaderboard_path)
    public_profiles = _read_json(public_agent_profiles_path)
    proof_bundle = _read_json(proof_bundle_path)

    summary_hash = str(public_summary["summary_hash"])
    leaderboard_hash = str(public_summary["leaderboard_hash"])
    proof_bundle_hash = str(public_summary["proof_bundle_hash"])

    if str(public_leaderboard["summary_hash"]) != summary_hash:
        raise ValueError("Public leaderboard summary_hash mismatch against public summary")
    if str(public_leaderboard["leaderboard_hash"]) != leaderboard_hash:
        raise ValueError("Public leaderboard leaderboard_hash mismatch against public summary")
    if str(public_leaderboard["proof_bundle_hash"]) != proof_bundle_hash:
        raise ValueError("Public leaderboard proof_bundle_hash mismatch against public summary")

    if str(public_profiles["summary_hash"]) != summary_hash:
        raise ValueError("Public agent profiles summary_hash mismatch against public summary")
    if str(public_profiles["leaderboard_hash"]) != leaderboard_hash:
        raise ValueError("Public agent profiles leaderboard_hash mismatch against public summary")
    if str(public_profiles["proof_bundle_hash"]) != proof_bundle_hash:
        raise ValueError("Public agent profiles proof_bundle_hash mismatch against public summary")

    if str(proof_bundle["bundle_hash"]) != proof_bundle_hash:
        raise ValueError("Proof bundle hash mismatch against public summary")
    manifest = dict(proof_bundle["manifest"])
    if str(manifest["leaderboard_hash"]) != leaderboard_hash:
        raise ValueError("Proof manifest leaderboard_hash mismatch against public summary")
    if str(manifest["tournament_summary_hash"]) != summary_hash:
        raise ValueError("Proof manifest tournament_summary_hash mismatch against public summary")

    top_3_agents = list(public_leaderboard["top_3"])
    agent_profile_count = len(list(public_profiles["profiles"]))
    public_artifact_refs = _build_public_artifact_refs()

    summary = {
        "total_rounds": int(public_summary["total_rounds"]),
        "total_markets": int(public_summary["total_markets"]),
        "total_agents": int(public_summary["total_agents"]),
        "top_agent_id": str(public_summary["top_agent_id"]),
        "top_agent_score": public_summary["top_agent_score"],
        "top_agent_accuracy": public_summary["top_agent_accuracy"],
        "top_consistency_agent_id": str(public_summary["top_consistency_agent_id"]),
    }

    index_payload = {
        "schema_version": "agent_arena.prediction_public_index_export.v1",
        "project": "ANVIANTA",
        "module": "prediction_market",
        "tournament_id": str(public_summary["tournament_id"]),
        "season_id": str(public_summary["season_id"]),
        "summary": summary,
        "top_3_agents": top_3_agents,
        "agent_profile_count": agent_profile_count,
        "public_artifact_refs": public_artifact_refs,
        "proof_bundle_hash": proof_bundle_hash,
        "leaderboard_hash": leaderboard_hash,
        "summary_hash": summary_hash,
        "generated_at": str(public_summary["generated_at"]),
        "disclaimers": list(DISCLAIMERS),
        "index_hash": "sha256:pending",
    }
    index_payload["index_hash"] = canonical_json_hash({k: v for k, v in index_payload.items() if k != "index_hash"})

    index_md = _build_index_markdown(index_payload)

    _write_json(public_index_json_path, index_payload)
    public_index_md_path.parent.mkdir(parents=True, exist_ok=True)
    public_index_md_path.write_text(index_md, encoding="utf-8")

    return {
        "schema_version": "agent_arena.prediction_public_index_export_result.v1",
        "index": index_payload,
        "index_markdown": index_md,
        "paths": {
            "index_json_path": str(public_index_json_path),
            "index_md_path": str(public_index_md_path),
        },
    }
