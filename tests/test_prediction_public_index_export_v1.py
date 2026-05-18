from __future__ import annotations

import ast
import importlib
import json
import socket
from pathlib import Path

from scripts.build_prediction_agent_public_profiles import build_agent_public_profiles
from scripts.build_prediction_public_index import build_public_index
from scripts.build_prediction_tournament_proof_bundle import build_prediction_tournament_proof_bundle
from scripts.build_prediction_tournament_public_export import build_public_export
from scripts.run_prediction_tournament_demo import run_prediction_tournament_demo


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _load(path: Path):
    return json.loads(_read(path))


def _setup_inputs() -> None:
    run_prediction_tournament_demo()
    build_prediction_tournament_proof_bundle()
    build_public_export()
    build_agent_public_profiles()


def test_index_json_generated() -> None:
    _setup_inputs()
    payload = build_public_index()
    path = Path(payload["paths"]["index_json_path"])
    assert path.exists()
    index_obj = _load(path)
    assert index_obj["schema_version"] == "agent_arena.prediction_public_index_export.v1"
    assert index_obj["project"] == "ANVIANTA"
    assert index_obj["module"] == "prediction_market"


def test_index_markdown_generated() -> None:
    _setup_inputs()
    payload = build_public_index()
    path = Path(payload["paths"]["index_md_path"])
    assert path.exists()
    text = _read(path)
    assert "ANVIANTA Prediction Market Public Index" in text
    assert "Public Artifact References" in text


def test_index_references_all_public_outputs() -> None:
    _setup_inputs()
    payload = build_public_index()
    index_obj = _load(Path(payload["paths"]["index_json_path"]))
    refs = set(index_obj["public_artifact_refs"].values())
    expected = {
        "artifacts/prediction_market/public/prediction_tournament_public_summary.json",
        "artifacts/prediction_market/public/prediction_tournament_public_card.md",
        "artifacts/prediction_market/public/prediction_tournament_public_leaderboard.json",
        "artifacts/prediction_market/public/agents/prediction_agent_profiles.json",
        "artifacts/prediction_market/proofs/prediction_tournament_proof_bundle.json",
    }
    assert expected.issubset(refs)


def test_only_relative_paths_in_index_refs() -> None:
    _setup_inputs()
    payload = build_public_index()
    index_obj = _load(Path(payload["paths"]["index_json_path"]))
    for rel_path in index_obj["public_artifact_refs"].values():
        assert not str(rel_path).startswith("/")
        assert "\\" not in str(rel_path)
        assert ".." not in str(rel_path)
        assert ":" not in str(rel_path[:2])


def test_no_private_secret_internal_markers() -> None:
    _setup_inputs()
    payload = build_public_index()
    combined = (
        _read(Path(payload["paths"]["index_json_path"]))
        + _read(Path(payload["paths"]["index_md_path"]))
    ).lower()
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
    assert all(marker not in combined for marker in forbidden)


def test_proof_hashes_match_public_summary_proof_bundle() -> None:
    _setup_inputs()
    payload = build_public_index()
    index_obj = _load(Path(payload["paths"]["index_json_path"]))
    public_summary = _load(
        Path("/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/public/prediction_tournament_public_summary.json")
    )
    proof_bundle = _load(
        Path("/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/proofs/prediction_tournament_proof_bundle.json")
    )
    assert index_obj["proof_bundle_hash"] == public_summary["proof_bundle_hash"]
    assert index_obj["leaderboard_hash"] == public_summary["leaderboard_hash"]
    assert index_obj["summary_hash"] == public_summary["summary_hash"]
    assert index_obj["proof_bundle_hash"] == proof_bundle["bundle_hash"]
    assert index_obj["leaderboard_hash"] == proof_bundle["manifest"]["leaderboard_hash"]
    assert index_obj["summary_hash"] == proof_bundle["manifest"]["tournament_summary_hash"]


def test_deterministic_repeated_output() -> None:
    _setup_inputs()
    a = build_public_index()
    ax = {
        "json": _read(Path(a["paths"]["index_json_path"])),
        "md": _read(Path(a["paths"]["index_md_path"])),
    }
    b = build_public_index()
    bx = {
        "json": _read(Path(b["paths"]["index_json_path"])),
        "md": _read(Path(b["paths"]["index_md_path"])),
    }
    assert ax == bx


def test_no_keeta_imports_or_calls() -> None:
    targets = [
        Path("agent_arena/prediction_market/public_index.py"),
        Path("scripts/build_prediction_public_index.py"),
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

    import agent_arena.prediction_market.public_index as mod

    reloaded = importlib.reload(mod)
    assert callable(reloaded.build_prediction_public_index)


def test_no_network_calls(monkeypatch) -> None:
    _setup_inputs()

    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in public index export")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = build_public_index()
    assert payload["index"]["disclaimers"][0] == "local deterministic simulation only"
