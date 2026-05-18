from __future__ import annotations

import ast
import importlib
import json
import socket
from pathlib import Path

from scripts.build_demo_trading_public_export import build_public_export
from scripts.build_demo_trading_tournament_proof_bundle import build_demo_trading_tournament_proof_bundle
from scripts.run_demo_trading_tournament_demo import run_demo_trading_tournament_demo


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _setup_inputs() -> None:
    run_demo_trading_tournament_demo()
    build_demo_trading_tournament_proof_bundle()


def test_public_summary_generated() -> None:
    _setup_inputs()
    payload = build_public_export()
    path = Path(payload["paths"]["public_summary_path"])
    assert path.exists()
    summary = json.loads(_read(path))
    assert summary["schema_version"] == "agent_arena.demo_trading_public_summary.v1"
    assert summary["project"] == "ANVIANTA"
    assert summary["module"] == "demo_trading"


def test_public_card_generated() -> None:
    _setup_inputs()
    payload = build_public_export()
    path = Path(payload["paths"]["public_card_path"])
    assert path.exists()
    text = _read(path)
    assert "Demo Trading Tournament Public Share Card" in text


def test_public_leaderboard_generated() -> None:
    _setup_inputs()
    payload = build_public_export()
    path = Path(payload["paths"]["public_leaderboard_path"])
    assert path.exists()
    leaderboard = json.loads(_read(path))
    assert leaderboard["schema_version"] == "agent_arena.demo_trading_public_leaderboard.v1"


def test_top_3_leaderboard_generated() -> None:
    _setup_inputs()
    payload = build_public_export()
    lb = json.loads(_read(Path(payload["paths"]["public_leaderboard_path"])))
    assert len(lb["top_3"]) == 3


def test_proof_hashes_match_proof_bundle() -> None:
    _setup_inputs()
    payload = build_public_export()
    summary = json.loads(_read(Path(payload["paths"]["public_summary_path"])))
    proof_bundle = json.loads(
        _read(
            Path(
                "/Users/mapco/ai-lab/agent_arena/artifacts/demo_trading/tournament/proofs/demo_trading_tournament_proof_bundle.json"
            )
        )
    )
    assert summary["proof_bundle_hash"] == proof_bundle["bundle_hash"]
    assert summary["leaderboard_hash"] == proof_bundle["manifest"]["leaderboard_hash"]
    assert summary["summary_hash"] == proof_bundle["manifest"]["summary_hash"]
    assert summary["result_chain_hash"] == proof_bundle["manifest"]["result_chain_hash"]
    assert summary["final_result_hash"] == proof_bundle["manifest"]["final_result_hash"]


def test_no_absolute_paths() -> None:
    _setup_inputs()
    payload = build_public_export()
    summary_text = _read(Path(payload["paths"]["public_summary_path"]))
    leaderboard_text = _read(Path(payload["paths"]["public_leaderboard_path"]))
    card_text = _read(Path(payload["paths"]["public_card_path"]))

    for text in (summary_text, leaderboard_text, card_text):
        assert "/Users/" not in text
        assert "C:\\\\" not in text
        assert "artifacts/demo_trading/tournament/" not in text


def test_no_secret_private_markers() -> None:
    _setup_inputs()
    payload = build_public_export()
    combined = (
        _read(Path(payload["paths"]["public_summary_path"]))
        + _read(Path(payload["paths"]["public_leaderboard_path"]))
        + _read(Path(payload["paths"]["public_card_path"]))
    ).lower()
    forbidden = [
        "private_key",
        "secret_key",
        "mnemonic",
        "passphrase",
        "wallet_seed",
        "exchange_key",
        "exchange_secret",
    ]
    assert all(marker not in combined for marker in forbidden)


def test_deterministic_repeated_output() -> None:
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


def test_no_keeta_imports_calls() -> None:
    targets = [
        Path("agent_arena/demo_trading/public_export.py"),
        Path("scripts/build_demo_trading_public_export.py"),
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

    import agent_arena.demo_trading.public_export as mod

    reloaded = importlib.reload(mod)
    assert callable(reloaded.build_demo_trading_public_export)


def test_no_network_calls(monkeypatch) -> None:
    _setup_inputs()

    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in demo trading public export")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = build_public_export()
    assert payload["public_summary"]["disclaimer"].startswith("Local deterministic simulation only")


def test_no_live_trading_exchange_integration() -> None:
    _setup_inputs()
    payload = build_public_export()
    summary = payload["public_summary"]
    assert "No live trading" in summary["disclaimer"]
    combined = (
        json.dumps(payload["public_summary"]).lower()
        + json.dumps(payload["public_leaderboard"]).lower()
        + payload["public_card_markdown"].lower()
    )
    forbidden = ["ccxt", "binance", "bybit", "kraken", "coinbase", "live execution"]
    assert all(marker not in combined for marker in forbidden)
