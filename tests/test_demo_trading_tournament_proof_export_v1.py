from __future__ import annotations

import ast
import importlib
import json
import socket
from pathlib import Path

from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.demo_trading_tournament_proof_export import (
    DEFAULT_BUNDLE_PATH,
    DEFAULT_LEADERBOARD_PATH,
    DEFAULT_MANIFEST_PATH,
    DEFAULT_RESULTS_PATH,
    DEFAULT_ROUND_PROOFS_PATH,
    DEFAULT_SUMMARY_PATH,
    build_demo_trading_tournament_proof_bundle as build_demo_trading_tournament_proof_models,
    export_demo_trading_tournament_proof_bundle,
)
from scripts.build_demo_trading_tournament_proof_bundle import build_demo_trading_tournament_proof_bundle
from scripts.run_demo_trading_tournament_demo import run_demo_trading_tournament_demo


def test_proof_hashes_deterministic() -> None:
    run_demo_trading_tournament_demo()
    a = build_demo_trading_tournament_proof_models()
    b = build_demo_trading_tournament_proof_models()
    assert a[0].manifest_hash == b[0].manifest_hash
    assert a[2].leaderboard_proof_hash == b[2].leaderboard_proof_hash
    assert a[3].bundle_hash == b[3].bundle_hash
    assert a[0].result_chain_hash == b[0].result_chain_hash


def test_missing_input_artifacts_fail_clearly(tmp_path: Path) -> None:
    run_demo_trading_tournament_demo()
    bad = tmp_path / "missing_tournament.json"
    try:
        export_demo_trading_tournament_proof_bundle(tournament_path=bad)
        raise AssertionError("expected FileNotFoundError for missing demo trading tournament artifact")
    except FileNotFoundError as exc:
        assert "Missing required demo trading tournament artifact" in str(exc)
        assert str(bad) in str(exc)


def test_bundle_references_all_required_artifacts() -> None:
    run_demo_trading_tournament_demo()
    payload = build_demo_trading_tournament_proof_bundle()
    required = {"tournament", "rounds", "results", "leaderboard", "summary"}
    assert set(payload["manifest"]["artifact_paths"].keys()) == required
    assert set(payload["manifest"]["artifact_hashes"].keys()) == required


def test_leaderboard_proof_hash_matches_leaderboard_artifact() -> None:
    run_demo_trading_tournament_demo()
    payload = build_demo_trading_tournament_proof_bundle()
    leaderboard_obj = json.loads(Path(DEFAULT_LEADERBOARD_PATH).read_text(encoding="utf-8"))
    expected_hash = canonical_json_hash(leaderboard_obj)
    assert payload["leaderboard_proof"]["leaderboard_hash"] == expected_hash
    assert payload["manifest"]["leaderboard_hash"] == expected_hash


def test_summary_proof_hash_matches_summary_artifact() -> None:
    run_demo_trading_tournament_demo()
    payload = build_demo_trading_tournament_proof_bundle()
    summary_obj = json.loads(Path(DEFAULT_SUMMARY_PATH).read_text(encoding="utf-8"))
    expected_hash = canonical_json_hash(summary_obj)
    assert payload["manifest"]["summary_hash"] == expected_hash


def test_result_chain_final_hash_included() -> None:
    run_demo_trading_tournament_demo()
    payload = build_demo_trading_tournament_proof_bundle()
    results_obj = json.loads(Path(DEFAULT_RESULTS_PATH).read_text(encoding="utf-8"))
    expected_final = results_obj[-1]["result_hash"]
    expected_chain = canonical_json_hash(
        [
            {
                "result_sequence_number": int(row.get("result_sequence_number", 0)),
                "previous_result_hash": row.get("previous_result_hash"),
                "result_hash": str(row.get("result_hash") or ""),
            }
            for row in sorted(results_obj, key=lambda item: int(item.get("result_sequence_number", 0)))
        ]
    )
    assert payload["manifest"]["final_result_hash"] == expected_final
    assert payload["manifest"]["result_chain_hash"] == expected_chain


def test_no_keeta_imports_calls() -> None:
    targets = [
        Path("agent_arena/proof/demo_trading_tournament_proof_export.py"),
        Path("scripts/build_demo_trading_tournament_proof_bundle.py"),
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

    import agent_arena.proof.demo_trading_tournament_proof_export as mod

    reloaded = importlib.reload(mod)
    assert callable(reloaded.export_demo_trading_tournament_proof_bundle)


def test_no_network_calls(monkeypatch) -> None:
    run_demo_trading_tournament_demo()

    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in demo trading tournament proof export")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = build_demo_trading_tournament_proof_bundle()
    assert payload["manifest"]["no_network_confirmation"] is True


def test_no_live_trading_exchange_real_funds_integration() -> None:
    run_demo_trading_tournament_demo()
    payload = build_demo_trading_tournament_proof_bundle()
    assert payload["manifest"]["no_live_trading_confirmation"] is True
    assert payload["manifest"]["no_real_funds_confirmation"] is True

    targets = [
        Path("agent_arena/proof/demo_trading_tournament_proof_export.py"),
        Path("scripts/build_demo_trading_tournament_proof_bundle.py"),
    ]
    imports: list[str] = []
    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            if isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
    forbidden = {"ccxt", "binance", "bybit", "kraken", "coinbase", "polymarket", "web3"}
    for name in imports:
        root = name.split(".")[0].lower()
        assert root not in forbidden


def test_outputs_written() -> None:
    run_demo_trading_tournament_demo()
    build_demo_trading_tournament_proof_bundle()
    assert Path(DEFAULT_MANIFEST_PATH).exists()
    assert Path(DEFAULT_ROUND_PROOFS_PATH).exists()
    assert Path(DEFAULT_BUNDLE_PATH).exists()
