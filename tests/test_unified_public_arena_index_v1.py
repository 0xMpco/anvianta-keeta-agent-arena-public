from __future__ import annotations

import ast
import importlib
import json
import socket
from pathlib import Path

from scripts.build_demo_trading_public_export import build_public_export as build_demo_public_export
from scripts.build_demo_trading_tournament_proof_bundle import build_demo_trading_tournament_proof_bundle
from scripts.build_unified_public_arena_index import build_unified_public_arena_index
from scripts.run_demo_trading_tournament_demo import run_demo_trading_tournament_demo


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _load(path: Path):
    return json.loads(_read(path))


def _setup_inputs() -> None:
    import subprocess

    subprocess.run(
        ["bin/agent-arena-run-prediction-public-export-smoke"],
        cwd="/Users/mapco/ai-lab/agent_arena",
        check=True,
        capture_output=True,
        text=True,
    )
    run_demo_trading_tournament_demo()
    build_demo_trading_tournament_proof_bundle()
    build_demo_public_export()


def test_unified_index_json_generated() -> None:
    _setup_inputs()
    payload = build_unified_public_arena_index()
    path = Path(payload["paths"]["index_json_path"])
    assert path.exists()
    obj = _load(path)
    assert obj["schema_version"] == "agent_arena.unified_public_arena_index.v1"
    assert obj["project"] == "ANVIANTA"


def test_unified_index_markdown_generated() -> None:
    _setup_inputs()
    payload = build_unified_public_arena_index()
    path = Path(payload["paths"]["index_md_path"])
    assert path.exists()
    text = _read(path)
    assert "ANVIANTA Unified Public Arena Index" in text


def test_prediction_module_included() -> None:
    _setup_inputs()
    payload = build_unified_public_arena_index()
    obj = _load(Path(payload["paths"]["index_json_path"]))
    assert "prediction_market" in obj["modules"]


def test_demo_trading_module_included() -> None:
    _setup_inputs()
    payload = build_unified_public_arena_index()
    obj = _load(Path(payload["paths"]["index_json_path"]))
    assert "demo_trading" in obj["modules"]


def test_only_relative_public_safe_refs() -> None:
    _setup_inputs()
    payload = build_unified_public_arena_index()
    obj = _load(Path(payload["paths"]["index_json_path"]))
    for module in obj["modules"].values():
        for rel in module["public_artifact_refs"].values():
            assert not str(rel).startswith("/")
            assert "\\" not in str(rel)
            assert ".." not in str(rel)
            assert ":" not in str(rel[:2])


def test_no_secret_private_internal_markers() -> None:
    _setup_inputs()
    payload = build_unified_public_arena_index()
    combined = (
        _read(Path(payload["paths"]["index_json_path"]))
        + _read(Path(payload["paths"]["index_md_path"]))
    ).lower()
    forbidden = [
        "private_key",
        "secret_key",
        "mnemonic",
        "passphrase",
        "wallet_seed",
        "exchange_secret",
        "raw error",
        "traceback",
        "private strategy",
    ]
    assert all(marker not in combined for marker in forbidden)


def test_no_absolute_paths() -> None:
    _setup_inputs()
    payload = build_unified_public_arena_index()
    combined = (
        _read(Path(payload["paths"]["index_json_path"]))
        + _read(Path(payload["paths"]["index_md_path"]))
    )
    assert "/Users/" not in combined
    assert "C:\\" not in combined


def test_deterministic_repeated_output() -> None:
    _setup_inputs()
    a = build_unified_public_arena_index()
    ax = {
        "json": _read(Path(a["paths"]["index_json_path"])),
        "md": _read(Path(a["paths"]["index_md_path"])),
    }
    b = build_unified_public_arena_index()
    bx = {
        "json": _read(Path(b["paths"]["index_json_path"])),
        "md": _read(Path(b["paths"]["index_md_path"])),
    }
    assert ax == bx


def test_no_keeta_imports_calls() -> None:
    targets = [Path("scripts/build_unified_public_arena_index.py")]
    imports = []
    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            if isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
    assert not any("keeta" in name.lower() for name in imports)

    import scripts.build_unified_public_arena_index as mod

    reloaded = importlib.reload(mod)
    assert callable(reloaded.build_unified_public_arena_index)


def test_no_network_calls(monkeypatch) -> None:
    _setup_inputs()

    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in unified public arena index builder")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = build_unified_public_arena_index()
    assert payload["index"]["disclaimers"][0] == "local deterministic simulation only"


def test_no_live_trading_exchange_integration() -> None:
    _setup_inputs()
    payload = build_unified_public_arena_index()
    combined = (
        json.dumps(payload["index"]).lower()
        + payload["index_markdown"].lower()
    )
    forbidden = ["ccxt", "binance", "bybit", "kraken", "coinbase", "live execution"]
    assert all(marker not in combined for marker in forbidden)
