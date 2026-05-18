from __future__ import annotations

import ast
import importlib
import json
import socket
import subprocess
from pathlib import Path

from scripts.run_unified_public_arena_smoke import (
    REQUIRED_ARTIFACT_REFS,
    run_unified_public_arena_smoke,
    validate_unified_public_arena_bundle,
)


ROOT = Path("/Users/mapco/ai-lab/agent_arena")
SMOKE_RESULT_PATH = ROOT / "artifacts/public_arena/unified_public_arena_smoke_result.json"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _load(path: Path):
    return json.loads(_read(path))


def test_smoke_command_runs_successfully() -> None:
    completed = subprocess.run(
        ["bin/agent-arena-run-unified-public-arena-smoke"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0
    stdout = json.loads(completed.stdout)
    assert stdout["status"] == "OK"
    assert stdout["smoke_result_path"] == "artifacts/public_arena/unified_public_arena_smoke_result.json"


def test_smoke_result_generated() -> None:
    payload = run_unified_public_arena_smoke()
    assert payload["result"]["status"] == "OK"
    assert SMOKE_RESULT_PATH.exists()
    result = _load(SMOKE_RESULT_PATH)
    assert result["schema_version"] == "agent_arena.unified_public_arena_smoke_bundle.v1"
    assert result["output_artifact"] == "artifacts/public_arena/unified_public_arena_smoke_result.json"


def test_repeated_smoke_run_deterministic() -> None:
    run_unified_public_arena_smoke()
    a = _read(SMOKE_RESULT_PATH)
    run_unified_public_arena_smoke()
    b = _read(SMOKE_RESULT_PATH)
    assert a == b


def test_missing_artifact_fails_clearly() -> None:
    run_unified_public_arena_smoke()
    bad_refs = dict(REQUIRED_ARTIFACT_REFS)
    bad_refs["demo_trading_public_summary_json"] = "artifacts/demo_trading/tournament/public/does_not_exist.json"

    try:
        validate_unified_public_arena_bundle(required_artifact_refs=bad_refs)
        raise AssertionError("expected missing artifact validation failure")
    except FileNotFoundError as exc:
        assert "Missing required unified public arena smoke artifact" in str(exc)
        assert "does_not_exist.json" in str(exc)


def test_no_keeta_imports_calls() -> None:
    targets = [
        Path("scripts/run_unified_public_arena_smoke.py"),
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

    import scripts.run_unified_public_arena_smoke as mod

    reloaded = importlib.reload(mod)
    assert callable(reloaded.run_unified_public_arena_smoke)


def test_no_network_calls(monkeypatch) -> None:
    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in unified public arena smoke bundle")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = run_unified_public_arena_smoke()
    assert payload["result"]["deterministic_repeated_run"] is True


def test_no_live_trading_exchange_integration() -> None:
    payload = run_unified_public_arena_smoke()
    combined = json.dumps(payload["result"]).lower()
    forbidden = ["ccxt", "binance", "bybit", "kraken", "coinbase", "live execution"]
    assert all(marker not in combined for marker in forbidden)


def test_no_private_internal_markers_in_public_outputs() -> None:
    run_unified_public_arena_smoke()
    result = _load(SMOKE_RESULT_PATH)

    forbidden = [
        "/users/",
        "c:\\\\",
        "private_key",
        "secret_key",
        "mnemonic",
        "passphrase",
        "wallet_seed",
        "traceback",
        "raw error",
        "private strategy",
        "raw decision reasoning",
    ]

    texts = [_read(ROOT / rel_path) for rel_path in result["public_output_paths"]]
    combined = "\n".join(texts).lower()
    assert all(marker not in combined for marker in forbidden)
