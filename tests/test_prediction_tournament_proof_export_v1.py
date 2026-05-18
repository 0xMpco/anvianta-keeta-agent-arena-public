from __future__ import annotations

import ast
import importlib
import json
import socket
from pathlib import Path

from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.prediction_tournament_proof_export import (
    DEFAULT_BUNDLE_PATH,
    DEFAULT_LEADERBOARD_PATH,
    DEFAULT_MANIFEST_PATH,
    DEFAULT_ROUND_PROOFS_PATH,
    DEFAULT_SUMMARY_PATH,
    build_prediction_tournament_proof_bundle as build_prediction_tournament_proof_models,
    export_prediction_tournament_proof_bundle,
)
from scripts.build_prediction_tournament_proof_bundle import build_prediction_tournament_proof_bundle
from scripts.run_prediction_tournament_demo import run_prediction_tournament_demo


def test_proof_hashes_are_deterministic() -> None:
    run_prediction_tournament_demo()
    a = build_prediction_tournament_proof_models()
    b = build_prediction_tournament_proof_models()
    assert a[0].manifest_hash == b[0].manifest_hash
    assert a[2].leaderboard_proof_hash == b[2].leaderboard_proof_hash
    assert a[3].bundle_hash == b[3].bundle_hash


def test_missing_input_artifacts_fail_clearly(tmp_path: Path) -> None:
    run_prediction_tournament_demo()
    bad = tmp_path / "missing_tournament.json"
    try:
        export_prediction_tournament_proof_bundle(tournament_path=bad)
        raise AssertionError("expected FileNotFoundError for missing tournament artifact")
    except FileNotFoundError as exc:
        assert "Missing required tournament artifact" in str(exc)
        assert str(bad) in str(exc)


def test_bundle_references_all_required_artifacts() -> None:
    run_prediction_tournament_demo()
    payload = build_prediction_tournament_proof_bundle()
    required = {"tournament", "rounds", "scores", "leaderboard", "summary"}
    assert set(payload["manifest"]["artifact_paths"].keys()) == required
    assert set(payload["manifest"]["artifact_hashes"].keys()) == required


def test_leaderboard_proof_hash_matches_leaderboard_artifact() -> None:
    run_prediction_tournament_demo()
    payload = build_prediction_tournament_proof_bundle()
    leaderboard_obj = json.loads(Path(DEFAULT_LEADERBOARD_PATH).read_text(encoding="utf-8"))
    expected_hash = canonical_json_hash(leaderboard_obj["cumulative_leaderboard"])
    assert payload["leaderboard_proof"]["leaderboard_hash"] == expected_hash
    assert payload["manifest"]["leaderboard_hash"] == expected_hash


def test_summary_proof_hash_matches_summary_artifact() -> None:
    run_prediction_tournament_demo()
    payload = build_prediction_tournament_proof_bundle()
    summary_obj = json.loads(Path(DEFAULT_SUMMARY_PATH).read_text(encoding="utf-8"))
    expected_hash = canonical_json_hash(summary_obj["summary"])
    assert payload["manifest"]["tournament_summary_hash"] == expected_hash


def test_no_keeta_imports_or_calls() -> None:
    targets = [
        Path("agent_arena/proof/prediction_tournament_proof_export.py"),
        Path("scripts/build_prediction_tournament_proof_bundle.py"),
    ]
    imports = []
    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            if isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
    assert not any("keeta" in name.lower() for name in imports)

    import agent_arena.proof.prediction_tournament_proof_export as mod

    reloaded = importlib.reload(mod)
    assert callable(reloaded.export_prediction_tournament_proof_bundle)


def test_no_network_calls(monkeypatch) -> None:
    run_prediction_tournament_demo()

    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in tournament proof export")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = build_prediction_tournament_proof_bundle()
    assert payload["manifest"]["no_network_confirmation"] is True


def test_no_live_trading_integration() -> None:
    run_prediction_tournament_demo()
    payload = build_prediction_tournament_proof_bundle()
    assert payload["manifest"]["no_live_trading_confirmation"] is True


def test_outputs_written() -> None:
    run_prediction_tournament_demo()
    build_prediction_tournament_proof_bundle()
    assert Path(DEFAULT_MANIFEST_PATH).exists()
    assert Path(DEFAULT_ROUND_PROOFS_PATH).exists()
    assert Path(DEFAULT_BUNDLE_PATH).exists()
