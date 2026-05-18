from __future__ import annotations

import ast
import importlib
import json
import socket
from pathlib import Path

from scripts.build_prediction_tournament_public_export import build_public_export
from scripts.build_prediction_tournament_proof_bundle import build_prediction_tournament_proof_bundle
from scripts.run_prediction_tournament_demo import run_prediction_tournament_demo


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _setup_inputs() -> None:
    run_prediction_tournament_demo()
    build_prediction_tournament_proof_bundle()


def test_public_summary_generated() -> None:
    _setup_inputs()
    payload = build_public_export()
    path = Path(payload["paths"]["public_summary_path"])
    assert path.exists()
    summary = json.loads(_read(path))
    assert summary["schema_version"] == "agent_arena.prediction_tournament_public_summary.v1"


def test_public_card_generated() -> None:
    _setup_inputs()
    payload = build_public_export()
    path = Path(payload["paths"]["public_card_path"])
    assert path.exists()
    text = _read(path)
    assert "Prediction Tournament Public Share Card" in text


def test_public_leaderboard_top_3_generated() -> None:
    _setup_inputs()
    payload = build_public_export()
    lb = json.loads(_read(Path(payload["paths"]["public_leaderboard_path"])))
    assert len(lb["top_3"]) == 3


def test_no_internal_paths_in_public_json_md() -> None:
    _setup_inputs()
    payload = build_public_export()
    summary_text = _read(Path(payload["paths"]["public_summary_path"]))
    leaderboard_text = _read(Path(payload["paths"]["public_leaderboard_path"]))
    card_text = _read(Path(payload["paths"]["public_card_path"]))

    for text in (summary_text, leaderboard_text, card_text):
        assert "/Users/" not in text
        assert "C:\\\\" not in text
        assert "artifacts/prediction_market/" not in text


def test_no_secrets_private_markers() -> None:
    _setup_inputs()
    payload = build_public_export()
    combined = (
        _read(Path(payload["paths"]["public_summary_path"]))
        + _read(Path(payload["paths"]["public_leaderboard_path"]))
        + _read(Path(payload["paths"]["public_card_path"]))
    ).lower()
    forbidden = [
        "anvianta_keeta_seed",
        "private_key",
        "secret_key",
        "mnemonic",
        "passphrase",
        "wallet_seed",
    ]
    assert all(marker not in combined for marker in forbidden)


def test_proof_hashes_match_proof_bundle() -> None:
    _setup_inputs()
    payload = build_public_export()
    summary = json.loads(_read(Path(payload["paths"]["public_summary_path"])))
    proof_bundle = json.loads(
        _read(
            Path(
                "/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/proofs/prediction_tournament_proof_bundle.json"
            )
        )
    )
    assert summary["proof_bundle_hash"] == proof_bundle["bundle_hash"]
    assert summary["leaderboard_hash"] == proof_bundle["manifest"]["leaderboard_hash"]
    assert summary["summary_hash"] == proof_bundle["manifest"]["tournament_summary_hash"]


def test_deterministic_output_across_repeated_runs() -> None:
    _setup_inputs()
    payload_a = build_public_export()
    a = {
        "summary": _read(Path(payload_a["paths"]["public_summary_path"])),
        "leaderboard": _read(Path(payload_a["paths"]["public_leaderboard_path"])),
        "card": _read(Path(payload_a["paths"]["public_card_path"])),
    }
    payload_b = build_public_export()
    b = {
        "summary": _read(Path(payload_b["paths"]["public_summary_path"])),
        "leaderboard": _read(Path(payload_b["paths"]["public_leaderboard_path"])),
        "card": _read(Path(payload_b["paths"]["public_card_path"])),
    }
    assert a == b


def test_no_keeta_imports_or_calls() -> None:
    targets = [
        Path("agent_arena/prediction_market/public_export.py"),
        Path("scripts/build_prediction_tournament_public_export.py"),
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

    import agent_arena.prediction_market.public_export as mod

    reloaded = importlib.reload(mod)
    assert callable(reloaded.build_prediction_tournament_public_export)


def test_no_network_calls(monkeypatch) -> None:
    _setup_inputs()

    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in public export")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = build_public_export()
    assert payload["public_summary"]["disclaimer"].startswith("Local deterministic simulation only")
