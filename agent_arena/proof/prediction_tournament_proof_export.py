from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.prediction_tournament_proof_v1 import (
    PredictionTournamentLeaderboardProof,
    PredictionTournamentProofBundle,
    PredictionTournamentProofManifest,
    PredictionTournamentRoundProof,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash, sha256_file


ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = ROOT / "artifacts" / "prediction_market"
PROOF_DIR = ARTIFACT_DIR / "proofs"

DEFAULT_TOURNAMENT_PATH = ARTIFACT_DIR / "prediction_tournament_demo.json"
DEFAULT_ROUNDS_PATH = ARTIFACT_DIR / "prediction_tournament_rounds_demo.json"
DEFAULT_SCORES_PATH = ARTIFACT_DIR / "prediction_tournament_scores_demo.json"
DEFAULT_LEADERBOARD_PATH = ARTIFACT_DIR / "prediction_tournament_leaderboard_demo.json"
DEFAULT_SUMMARY_PATH = ARTIFACT_DIR / "prediction_tournament_summary_demo.json"

DEFAULT_MANIFEST_PATH = PROOF_DIR / "prediction_tournament_proof_manifest.json"
DEFAULT_ROUND_PROOFS_PATH = PROOF_DIR / "prediction_tournament_round_proofs.json"
DEFAULT_LEADERBOARD_PROOF_PATH = PROOF_DIR / "prediction_tournament_leaderboard_proof.json"
DEFAULT_BUNDLE_PATH = PROOF_DIR / "prediction_tournament_proof_bundle.json"


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Missing required tournament artifact: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def _round_proof_hash_material(
    *,
    round_row: dict[str, Any],
    round_leaderboard_rows: list[dict[str, Any]],
    round_scores_rows: list[dict[str, Any]],
) -> str:
    return canonical_json_hash(
        {
            "round": round_row,
            "round_leaderboard": round_leaderboard_rows,
            "round_scores": round_scores_rows,
        }
    )


def _build_manifest_hash(manifest: PredictionTournamentProofManifest) -> str:
    material = manifest.model_dump(mode="json")
    material["manifest_hash"] = None
    return canonical_json_hash(material)


def _build_leaderboard_proof_hash(proof: PredictionTournamentLeaderboardProof) -> str:
    material = proof.model_dump(mode="json")
    material["leaderboard_proof_hash"] = None
    return canonical_json_hash(material)


def _build_bundle_hash(bundle: PredictionTournamentProofBundle) -> str:
    material = bundle.model_dump(mode="json")
    material["bundle_hash"] = None
    return canonical_json_hash(material)


def build_prediction_tournament_proof_bundle(
    *,
    tournament_path: Path = DEFAULT_TOURNAMENT_PATH,
    rounds_path: Path = DEFAULT_ROUNDS_PATH,
    scores_path: Path = DEFAULT_SCORES_PATH,
    leaderboard_path: Path = DEFAULT_LEADERBOARD_PATH,
    summary_path: Path = DEFAULT_SUMMARY_PATH,
) -> tuple[
    PredictionTournamentProofManifest,
    list[PredictionTournamentRoundProof],
    PredictionTournamentLeaderboardProof,
    PredictionTournamentProofBundle,
]:
    tournament_payload = _read_json(tournament_path)
    rounds_payload = _read_json(rounds_path)
    scores_payload = _read_json(scores_path)
    leaderboard_payload = _read_json(leaderboard_path)
    summary_payload = _read_json(summary_path)

    tournament = dict(tournament_payload["tournament"])
    tournament_id = str(tournament["tournament_id"])
    season_id = str(tournament["season_id"])

    round_rows = list(rounds_payload["rounds"])
    round_leaderboards = dict(rounds_payload["round_leaderboards"])
    score_rows = list(scores_payload["scores"])
    leaderboard_rows = list(leaderboard_payload["cumulative_leaderboard"])
    summary_row = dict(summary_payload["summary"])

    generated_at = datetime.fromisoformat(str(summary_payload["generated_at"]).replace("Z", "+00:00"))
    generated_at = generated_at.astimezone(UTC).replace(microsecond=0)

    artifact_paths = {
        "tournament": str(tournament_path),
        "rounds": str(rounds_path),
        "scores": str(scores_path),
        "leaderboard": str(leaderboard_path),
        "summary": str(summary_path),
    }
    artifact_hashes = {name: sha256_file(Path(path)) for name, path in artifact_paths.items()}

    round_proofs: list[PredictionTournamentRoundProof] = []
    round_ids: list[str] = []
    for round_row in round_rows:
        round_id = str(round_row["round_id"])
        round_ids.append(round_id)
        round_lb_rows = list(round_leaderboards.get(round_id, []))
        round_scores_rows = [row for row in score_rows if str(row.get("round_id")) == round_id]

        round_proofs.append(
            PredictionTournamentRoundProof(
                tournament_id=tournament_id,
                season_id=season_id,
                round_id=round_id,
                round_number=int(round_row["round_number"]),
                markets=list(round_row.get("markets", [])),
                round_artifact_path=str(rounds_path),
                scores_artifact_path=str(scores_path),
                round_leaderboard_hash=canonical_json_hash(round_lb_rows),
                round_scores_hash=canonical_json_hash(round_scores_rows),
                round_proof_hash=_round_proof_hash_material(
                    round_row=round_row,
                    round_leaderboard_rows=round_lb_rows,
                    round_scores_rows=round_scores_rows,
                ),
            )
        )

    leaderboard_hash = canonical_json_hash(leaderboard_rows)
    summary_hash = canonical_json_hash(summary_row)

    leaderboard_proof = PredictionTournamentLeaderboardProof(
        tournament_id=tournament_id,
        season_id=season_id,
        leaderboard_artifact_path=str(leaderboard_path),
        leaderboard_artifact_hash=sha256_file(leaderboard_path),
        leaderboard_hash=leaderboard_hash,
        entry_count=len(leaderboard_rows),
        top_ranked_agent_id=str(leaderboard_rows[0]["agent_id"]) if leaderboard_rows else "none",
        leaderboard_proof_hash="sha256:pending",
    )
    leaderboard_proof.leaderboard_proof_hash = _build_leaderboard_proof_hash(leaderboard_proof)

    manifest = PredictionTournamentProofManifest(
        tournament_id=tournament_id,
        season_id=season_id,
        round_ids=round_ids,
        artifact_paths=artifact_paths,
        artifact_hashes=artifact_hashes,
        leaderboard_hash=leaderboard_hash,
        tournament_summary_hash=summary_hash,
        generated_at=generated_at,
        proof_version="v1",
        deterministic_replay_note="Deterministic local replay only; hashes are reproducible from fixed tournament artifacts.",
        no_network_confirmation=True,
        no_keeta_submit_confirmation=True,
        no_live_trading_confirmation=True,
        manifest_hash="sha256:pending",
    )
    manifest.manifest_hash = _build_manifest_hash(manifest)

    bundle = PredictionTournamentProofBundle(
        generated_at=generated_at,
        manifest=manifest,
        round_proofs=round_proofs,
        leaderboard_proof=leaderboard_proof,
        bundle_hash="sha256:pending",
    )
    bundle.bundle_hash = _build_bundle_hash(bundle)

    return manifest, round_proofs, leaderboard_proof, bundle


def export_prediction_tournament_proof_bundle(
    *,
    tournament_path: Path = DEFAULT_TOURNAMENT_PATH,
    rounds_path: Path = DEFAULT_ROUNDS_PATH,
    scores_path: Path = DEFAULT_SCORES_PATH,
    leaderboard_path: Path = DEFAULT_LEADERBOARD_PATH,
    summary_path: Path = DEFAULT_SUMMARY_PATH,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    round_proofs_path: Path = DEFAULT_ROUND_PROOFS_PATH,
    leaderboard_proof_path: Path = DEFAULT_LEADERBOARD_PROOF_PATH,
    bundle_path: Path = DEFAULT_BUNDLE_PATH,
) -> dict[str, Any]:
    manifest, round_proofs, leaderboard_proof, bundle = build_prediction_tournament_proof_bundle(
        tournament_path=tournament_path,
        rounds_path=rounds_path,
        scores_path=scores_path,
        leaderboard_path=leaderboard_path,
        summary_path=summary_path,
    )

    manifest_payload = manifest.model_dump(mode="json")
    round_proofs_payload = {
        "schema_version": "agent_arena.prediction_tournament_round_proofs_export.v1",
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
        "schema_version": "agent_arena.prediction_tournament_proof_export_result.v1",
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
