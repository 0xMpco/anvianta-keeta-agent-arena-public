from __future__ import annotations

import ast
import importlib
import json
import socket
from pathlib import Path

from scripts.build_prediction_developer_demo_package import build_prediction_developer_demo_package
from scripts.run_prediction_public_export_smoke import run_prediction_public_export_smoke


README_PATH = Path("/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/public/developer_demo/README.md")
MANIFEST_PATH = Path("/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/public/developer_demo/demo_manifest.json")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _load(path: Path):
    return json.loads(_read(path))


def _setup() -> None:
    run_prediction_public_export_smoke()


def test_developer_demo_readme_generated() -> None:
    _setup()
    payload = build_prediction_developer_demo_package()
    readme_path = Path(payload["paths"]["developer_demo_readme_path"])
    assert readme_path.exists()
    text = _read(readme_path)
    assert "Prediction Developer Demo Package" in text
    assert "bin/agent-arena-run-prediction-public-export-smoke" in text


def test_demo_manifest_generated() -> None:
    _setup()
    payload = build_prediction_developer_demo_package()
    manifest_path = Path(payload["paths"]["developer_demo_manifest_path"])
    assert manifest_path.exists()
    manifest = _load(manifest_path)
    assert manifest["package_version"] == "prediction_developer_demo_package.v1"
    assert manifest["module"] == "prediction_market"


def test_manifest_references_existing_public_proof_artifacts() -> None:
    _setup()
    build_prediction_developer_demo_package()
    manifest = _load(MANIFEST_PATH)
    root = Path("/Users/mapco/ai-lab/agent_arena")
    for rel_path in manifest["public_artifacts"]:
        assert (root / rel_path).exists()
    for rel_path in manifest["proof_artifacts"]:
        assert (root / rel_path).exists()


def test_readme_includes_required_disclaimers() -> None:
    _setup()
    build_prediction_developer_demo_package()
    text = _read(README_PATH).lower()
    required = [
        "local deterministic simulation only",
        "no live trading",
        "no financial advice",
        "no real-money outcome",
        "no blockchain write unless explicitly anchored later",
    ]
    assert all(item in text for item in required)


def test_no_internal_absolute_paths() -> None:
    _setup()
    build_prediction_developer_demo_package()
    combined = (_read(README_PATH) + _read(MANIFEST_PATH)).lower()
    assert "/users/" not in combined
    assert "c:\\\\" not in combined


def test_no_secret_private_markers() -> None:
    _setup()
    build_prediction_developer_demo_package()
    combined = (_read(README_PATH) + _read(MANIFEST_PATH)).lower()
    forbidden = [
        "private_key",
        "secret_key",
        "mnemonic",
        "passphrase",
        "wallet_seed",
        "raw decision reasoning",
        "private strategy",
    ]
    assert all(item not in combined for item in forbidden)


def test_deterministic_output() -> None:
    _setup()
    build_prediction_developer_demo_package()
    a = {
        "readme": _read(README_PATH),
        "manifest": _read(MANIFEST_PATH),
    }
    build_prediction_developer_demo_package()
    b = {
        "readme": _read(README_PATH),
        "manifest": _read(MANIFEST_PATH),
    }
    assert a == b


def test_no_keeta_imports_calls() -> None:
    targets = [
        Path("scripts/build_prediction_developer_demo_package.py"),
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

    import scripts.build_prediction_developer_demo_package as mod

    reloaded = importlib.reload(mod)
    assert callable(reloaded.build_prediction_developer_demo_package)


def test_no_network_calls(monkeypatch) -> None:
    _setup()

    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in developer demo package builder")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = build_prediction_developer_demo_package()
    assert payload["status"] == "OK"
