from __future__ import annotations

import json
from pathlib import Path

from agent_arena.proof.holdout_manifest_precommit import (
    build_holdout_manifest_precommit,
    verify_holdout_manifest_precommit,
)


def test_holdout_precommit_passes_when_unchanged(tmp_path: Path) -> None:
    manifest = tmp_path / "holdout_manifest_v1.json"
    manifest.write_text(json.dumps({"manifest_id": "m1"}, sort_keys=True), encoding="utf-8")
    precommit = tmp_path / "precommit.json"
    precommit.write_text(json.dumps(build_holdout_manifest_precommit(holdout_manifest_path=manifest)), encoding="utf-8")

    out = verify_holdout_manifest_precommit(holdout_manifest_path=manifest, precommit_path=precommit)
    assert out["status"] == "PASS"


def test_holdout_precommit_fails_when_manifest_changes(tmp_path: Path) -> None:
    manifest = tmp_path / "holdout_manifest_v1.json"
    manifest.write_text(json.dumps({"manifest_id": "m1"}, sort_keys=True), encoding="utf-8")
    precommit = tmp_path / "precommit.json"
    precommit.write_text(json.dumps(build_holdout_manifest_precommit(holdout_manifest_path=manifest)), encoding="utf-8")
    manifest.write_text(json.dumps({"manifest_id": "m2"}, sort_keys=True), encoding="utf-8")

    out = verify_holdout_manifest_precommit(holdout_manifest_path=manifest, precommit_path=precommit)
    assert out["status"] == "FAIL"


def test_holdout_precommit_fails_when_manifest_missing(tmp_path: Path) -> None:
    manifest = tmp_path / "holdout_manifest_v1.json"
    precommit = tmp_path / "precommit.json"
    precommit.write_text(json.dumps({"holdout_manifest_sha256": "sha256:abc"}), encoding="utf-8")
    out = verify_holdout_manifest_precommit(holdout_manifest_path=manifest, precommit_path=precommit)
    assert out["status"] == "FAIL"


def test_holdout_precommit_fails_when_malformed_precommit(tmp_path: Path) -> None:
    manifest = tmp_path / "holdout_manifest_v1.json"
    manifest.write_text(json.dumps({"manifest_id": "m1"}, sort_keys=True), encoding="utf-8")
    precommit = tmp_path / "precommit.json"
    precommit.write_text("{", encoding="utf-8")

    out = verify_holdout_manifest_precommit(holdout_manifest_path=manifest, precommit_path=precommit)
    assert out["status"] == "FAIL"
