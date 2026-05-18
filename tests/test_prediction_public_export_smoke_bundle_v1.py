from __future__ import annotations

import ast
import importlib
import json
import socket
from pathlib import Path

from scripts.run_prediction_public_export_smoke import (
    REQUIRED_ARTIFACT_REFS,
    run_prediction_public_export_smoke,
    validate_prediction_public_export_bundle,
)


SMOKE_RESULT_PATH = Path(
    "/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/public/prediction_public_export_smoke_result.json"
)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _load(path: Path):
    return json.loads(_read(path))


def test_smoke_command_runs_successfully() -> None:
    payload = run_prediction_public_export_smoke()
    assert payload["result"]["status"] == "OK"
    assert payload["result"]["first_run_step_count"] == 5
    assert payload["result"]["second_run_step_count"] == 5


def test_smoke_result_generated() -> None:
    run_prediction_public_export_smoke()
    assert SMOKE_RESULT_PATH.exists()
    result = _load(SMOKE_RESULT_PATH)
    assert result["schema_version"] == "agent_arena.prediction_public_export_smoke_bundle.v1"
    assert result["output_artifact"] == "artifacts/prediction_market/public/prediction_public_export_smoke_result.json"


def test_repeated_smoke_run_deterministic() -> None:
    run_prediction_public_export_smoke()
    a = _read(SMOKE_RESULT_PATH)
    run_prediction_public_export_smoke()
    b = _read(SMOKE_RESULT_PATH)
    assert a == b


def test_missing_artifact_fails_clearly() -> None:
    run_prediction_public_export_smoke()
    bad_refs = dict(REQUIRED_ARTIFACT_REFS)
    bad_refs["public_summary_json"] = "artifacts/prediction_market/public/does_not_exist.json"

    try:
        validate_prediction_public_export_bundle(required_artifact_refs=bad_refs)
        raise AssertionError("expected missing artifact validation failure")
    except FileNotFoundError as exc:
        assert "Missing required smoke artifact" in str(exc)
        assert "does_not_exist.json" in str(exc)


def test_no_keeta_imports_calls() -> None:
    targets = [
        Path("scripts/run_prediction_public_export_smoke.py"),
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

    import scripts.run_prediction_public_export_smoke as mod

    reloaded = importlib.reload(mod)
    assert callable(reloaded.run_prediction_public_export_smoke)


def test_no_network_calls(monkeypatch) -> None:
    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in prediction public export smoke")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = run_prediction_public_export_smoke()
    assert payload["result"]["deterministic_repeated_run"] is True


def test_no_private_internal_markers_in_public_outputs() -> None:
    run_prediction_public_export_smoke()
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
        "keeta submit",
        "private strategy",
        "raw decision reasoning",
    ]

    texts = [
        _read(Path("/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/public/prediction_tournament_public_summary.json")),
        _read(Path("/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/public/prediction_tournament_public_leaderboard.json")),
        _read(Path("/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/public/prediction_tournament_public_card.md")),
        _read(Path("/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/public/agents/prediction_agent_profiles.json")),
        _read(Path("/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/public/index.json")),
        _read(Path("/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/public/index.md")),
        json.dumps(result),
    ]
    combined = "\n".join(texts).lower()
    assert all(marker not in combined for marker in forbidden)
