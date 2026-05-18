from __future__ import annotations

import json
from pathlib import Path

import pytest

import agent_arena.proof.public_root_hash_mirror as mirror


def test_root_hash_is_deterministic_for_same_inputs(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(mirror, "ROOT", tmp_path)
    artifact_path = tmp_path / "a.json"
    artifact_path.write_text(json.dumps({"x": 1}, sort_keys=True), encoding="utf-8")
    spec = [{"artifact_name": "a", "artifact_path": "a.json", "artifact_type": "json"}]

    one = mirror.build_public_root_hash_mirror(project="ANVIANTA", environment_label="test", artifact_specs=spec)
    two = mirror.build_public_root_hash_mirror(project="ANVIANTA", environment_label="test", artifact_specs=spec)
    assert one["aggregate_root_hash"] == two["aggregate_root_hash"]


def test_root_hash_changes_when_source_changes(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(mirror, "ROOT", tmp_path)
    artifact_path = tmp_path / "a.json"
    artifact_path.write_text(json.dumps({"x": 1}, sort_keys=True), encoding="utf-8")
    spec = [{"artifact_name": "a", "artifact_path": "a.json", "artifact_type": "json"}]

    one = mirror.build_public_root_hash_mirror(project="ANVIANTA", environment_label="test", artifact_specs=spec)
    artifact_path.write_text(json.dumps({"x": 2}, sort_keys=True), encoding="utf-8")
    two = mirror.build_public_root_hash_mirror(project="ANVIANTA", environment_label="test", artifact_specs=spec)
    assert one["aggregate_root_hash"] != two["aggregate_root_hash"]


def test_missing_artifact_emits_warning(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(mirror, "ROOT", tmp_path)
    spec = [{"artifact_name": "missing", "artifact_path": "missing.json", "artifact_type": "json"}]

    payload = mirror.build_public_root_hash_mirror(project="ANVIANTA", environment_label="test", artifact_specs=spec)
    assert payload["missing_artifacts"] == ["missing"]
    assert payload["warnings"]


def test_invalid_path_is_rejected() -> None:
    spec = [{"artifact_name": "bad", "artifact_path": "../../etc/passwd", "artifact_type": "json"}]
    with pytest.raises(ValueError):
        mirror.build_public_root_hash_mirror(project="ANVIANTA", environment_label="test", artifact_specs=spec)


def test_optional_keeta_receipt_missing_is_reported(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(mirror, "ROOT", tmp_path)
    spec = [{"artifact_name": "keeta_anchor_receipt_latest", "artifact_path": "runtime/keeta/anchor_receipts/anchor_receipt_latest.json", "artifact_type": "json"}]
    payload = mirror.build_public_root_hash_mirror(project="ANVIANTA", environment_label="test", artifact_specs=spec)
    assert "keeta_anchor_receipt_latest" in payload["missing_artifacts"]


def test_optional_keeta_receipt_present_is_hashed(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(mirror, "ROOT", tmp_path)
    receipt = tmp_path / "runtime" / "keeta" / "anchor_receipts" / "anchor_receipt_latest.json"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps({"verification_result": "PASS"}), encoding="utf-8")
    spec = [{"artifact_name": "keeta_anchor_receipt_latest", "artifact_path": "runtime/keeta/anchor_receipts/anchor_receipt_latest.json", "artifact_type": "json"}]
    payload = mirror.build_public_root_hash_mirror(project="ANVIANTA", environment_label="test", artifact_specs=spec)
    assert payload["source_artifacts"][0]["exists"] is True
    assert isinstance(payload["source_artifacts"][0]["sha256"], str)
