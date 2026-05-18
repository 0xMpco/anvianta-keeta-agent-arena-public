from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.demo_trading_tournament_proof_v1 import (
    DemoTradingTournamentLeaderboardProof,
    DemoTradingTournamentProofBundle,
    DemoTradingTournamentProofManifest,
    DemoTradingTournamentRoundProof,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash, sha256_file


ROOT = Path(__file__).resolve().parents[2]
TOURNAMENT_DIR = ROOT / "artifacts" / "demo_trading" / "tournament"
PROOF_DIR = TOURNAMENT_DIR / "proofs"

DEFAULT_TOURNAMENT_PATH = TOURNAMENT_DIR / "demo_trading_tournament.json"
DEFAULT_ROUNDS_PATH = TOURNAMENT_DIR / "demo_trading_tournament_rounds.json"
DEFAULT_RESULTS_PATH = TOURNAMENT_DIR / "demo_trading_tournament_results.json"
DEFAULT_LEADERBOARD_PATH = TOURNAMENT_DIR / "demo_trading_tournament_leaderboard.json"
DEFAULT_SUMMARY_PATH = TOURNAMENT_DIR / "demo_trading_tournament_summary.json"

DEFAULT_MANIFEST_PATH = PROOF_DIR / "demo_trading_tournament_proof_manifest.json"
DEFAULT_ROUND_PROOFS_PATH = PROOF_DIR / "demo_trading_tournament_round_proofs.json"
DEFAULT_LEADERBOARD_PROOF_PATH = PROOF_DIR / "demo_trading_tournament_leaderboard_proof.json"
DEFAULT_BUNDLE_PATH = PROOF_DIR / "demo_trading_tournament_proof_bundle.json"


def _read_json(path: Path) -> dict[str, Any] | list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Missing required demo trading tournament artifact: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def _manifest_hash(manifest: DemoTradingTournamentProofManifest) -> str:
    payload = manifest.model_dump(mode="json")
    payload["manifest_hash"] = None
    return canonical_json_hash(payload)


def _leaderboard_proof_hash(proof: DemoTradingTournamentLeaderboardProof) -> str:
    payload = proof.model_dump(mode="json")
    payload["leaderboard_proof_hash"] = None
    return canonical_json_hash(payload)


def _bundle_hash(bundle: DemoTradingTournamentProofBundle) -> str:
    payload = bundle.model_dump(mode="json")
    payload["bundle_hash"] = None
    return canonical_json_hash(payload)


def _round_proof_hash(
    *,
    round_row: dict[str, Any],
    round_results: list[dict[str, Any]],
) -> str:
    return canonical_json_hash({"round": round_row, "round_results": round_results})


def _derive_season_id(tournament_id: str, generated_at: datetime) -> str:
    return f"{tournament_id}_season_{generated_at.year}_v1"


def _result_chain_hash(result_rows: list[dict[str, Any]]) -> str:
    material = [
        {
            "result_sequence_number": int(row.get("result_sequence_number", 0)),
            "previous_result_hash": row.get("previous_result_hash"),
            "result_hash": str(row.get("result_hash") or ""),
        }
        for row in sorted(result_rows, key=lambda item: int(item.get("result_sequence_number", 0)))
    ]
    return canonical_json_hash(material)


def build_demo_trading_tournament_proof_bundle(
    *,
    tournament_path: Path = DEFAULT_TOURNAMENT_PATH,
    rounds_path: Path = DEFAULT_ROUNDS_PATH,
    results_path: Path = DEFAULT_RESULTS_PATH,
    leaderboard_path: Path = DEFAULT_LEADERBOARD_PATH,
    summary_path: Path = DEFAULT_SUMMARY_PATH,
) -> tuple[
    DemoTradingTournamentProofManifest,
    list[DemoTradingTournamentRoundProof],
    DemoTradingTournamentLeaderboardProof,
    DemoTradingTournamentProofBundle,
]:
    tournament_payload = _read_json(tournament_path)
    rounds_payload = _read_json(rounds_path)
    results_payload = _read_json(results_path)
    leaderboard_payload = _read_json(leaderboard_path)
    summary_payload = _read_json(summary_path)

    if not isinstance(tournament_payload, dict):
        raise ValueError("Tournament artifact must be a JSON object")
    if not isinstance(rounds_payload, list):
        raise ValueError("Rounds artifact must be a JSON list")
    if not isinstance(results_payload, list):
        raise ValueError("Results artifact must be a JSON list")
    if not isinstance(leaderboard_payload, list):
        raise ValueError("Leaderboard artifact must be a JSON list")
    if not isinstance(summary_payload, dict):
        raise ValueError("Summary artifact must be a JSON object")

    tournament_id = str(tournament_payload["tournament_id"])
    generated_at = datetime.fromisoformat(str(summary_payload["generated_at"]).replace("Z", "+00:00"))
    generated_at = generated_at.astimezone(UTC).replace(microsecond=0)
    season_id = _derive_season_id(tournament_id, generated_at)

    round_rows = list(rounds_payload)
    result_rows = list(results_payload)
    leaderboard_rows = list(leaderboard_payload)
    summary_row = dict(summary_payload)

    round_ids: list[str] = [str(row["round_id"]) for row in round_rows]

    artifact_paths = {
        "tournament": str(tournament_path),
        "rounds": str(rounds_path),
        "results": str(results_path),
        "leaderboard": str(leaderboard_path),
        "summary": str(summary_path),
    }
    artifact_hashes = {name: sha256_file(Path(path)) for name, path in artifact_paths.items()}

    round_proofs: list[DemoTradingTournamentRoundProof] = []
    for round_row in round_rows:
        round_id = str(round_row["round_id"])
        round_results = [row for row in result_rows if str(row.get("round_id")) == round_id]
        round_proofs.append(
            DemoTradingTournamentRoundProof(
                tournament_id=tournament_id,
                season_id=season_id,
                round_id=round_id,
                round_index=int(round_row["round_index"]),
                markets=list(round_row.get("markets", [])),
                round_artifact_path=str(rounds_path),
                results_artifact_path=str(results_path),
                round_definition_hash=canonical_json_hash(round_row),
                round_results_hash=canonical_json_hash(round_results),
                round_proof_hash=_round_proof_hash(round_row=round_row, round_results=round_results),
            )
        )

    leaderboard_hash = canonical_json_hash(leaderboard_rows)
    summary_hash = canonical_json_hash(summary_row)
    final_result_hash = str(result_rows[-1]["result_hash"]) if result_rows else canonical_json_hash([])
    chain_hash = _result_chain_hash(result_rows)

    leaderboard_proof = DemoTradingTournamentLeaderboardProof(
        tournament_id=tournament_id,
        season_id=season_id,
        leaderboard_artifact_path=str(leaderboard_path),
        leaderboard_artifact_hash=sha256_file(leaderboard_path),
        leaderboard_hash=leaderboard_hash,
        entry_count=len(leaderboard_rows),
        top_ranked_agent_id=str(leaderboard_rows[0]["agent_id"]) if leaderboard_rows else "none",
        leaderboard_proof_hash="sha256:pending",
    )
    leaderboard_proof.leaderboard_proof_hash = _leaderboard_proof_hash(leaderboard_proof)

    manifest = DemoTradingTournamentProofManifest(
        tournament_id=tournament_id,
        season_id=season_id,
        round_ids=round_ids,
        artifact_paths=artifact_paths,
        artifact_hashes=artifact_hashes,
        leaderboard_hash=leaderboard_hash,
        summary_hash=summary_hash,
        result_chain_hash=chain_hash,
        final_result_hash=final_result_hash,
        generated_at=generated_at,
        proof_version="v1",
        deterministic_replay_note="Deterministic local replay only; proof hashes are reproducible from fixed tournament artifacts.",
        no_network_confirmation=True,
        no_keeta_submit_confirmation=True,
        no_live_trading_confirmation=True,
        no_real_funds_confirmation=True,
        manifest_hash="sha256:pending",
    )
    manifest.manifest_hash = _manifest_hash(manifest)

    bundle = DemoTradingTournamentProofBundle(
        generated_at=generated_at,
        manifest=manifest,
        round_proofs=round_proofs,
        leaderboard_proof=leaderboard_proof,
        bundle_hash="sha256:pending",
    )
    bundle.bundle_hash = _bundle_hash(bundle)

    return manifest, round_proofs, leaderboard_proof, bundle


def export_demo_trading_tournament_proof_bundle(
    *,
    tournament_path: Path = DEFAULT_TOURNAMENT_PATH,
    rounds_path: Path = DEFAULT_ROUNDS_PATH,
    results_path: Path = DEFAULT_RESULTS_PATH,
    leaderboard_path: Path = DEFAULT_LEADERBOARD_PATH,
    summary_path: Path = DEFAULT_SUMMARY_PATH,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    round_proofs_path: Path = DEFAULT_ROUND_PROOFS_PATH,
    leaderboard_proof_path: Path = DEFAULT_LEADERBOARD_PROOF_PATH,
    bundle_path: Path = DEFAULT_BUNDLE_PATH,
) -> dict[str, Any]:
    manifest, round_proofs, leaderboard_proof, bundle = build_demo_trading_tournament_proof_bundle(
        tournament_path=tournament_path,
        rounds_path=rounds_path,
        results_path=results_path,
        leaderboard_path=leaderboard_path,
        summary_path=summary_path,
    )

    manifest_payload = manifest.model_dump(mode="json")
    round_proofs_payload = {
        "schema_version": "agent_arena.demo_trading_tournament_round_proofs_export.v1",
        "generated_at": manifest.generated_at.isoformat().replace("+00:00", "Z"),
        "round_proofs": [row.model_dump(mode="json") for row in round_proofs],
    }
    leaderboard_proof_payload = leaderboard_proof.model_dump(mode="json")
    bundle_payload = bundle.model_dump(mode="json")

    _write_json(manifest_path, manifest_payload)
    _write_json(round_proofs_path, round_proofs_payload)
    _write_json(leaderboard_proof_path, leaderboard_proof_payload)
    _write_json(bundle_path, bundle_payload)

    return {
        "schema_version": "agent_arena.demo_trading_tournament_proof_export_result.v1",
        "manifest": manifest_payload,
        "round_proofs": round_proofs_payload,
        "leaderboard_proof": leaderboard_proof_payload,
        "bundle": bundle_payload,
        "paths": {
            "manifest_path": str(manifest_path),
            "round_proofs_path": str(round_proofs_path),
            "leaderboard_proof_path": str(leaderboard_proof_path),
            "bundle_path": str(bundle_path),
        },
    }
