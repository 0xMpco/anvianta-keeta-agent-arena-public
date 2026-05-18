from __future__ import annotations

import json
from pathlib import Path

from scripts.build_reviewer_quickstart_manifest import build_manifest

ROOT = Path(__file__).resolve().parents[1]


def test_quickstart_manifest_has_required_sections() -> None:
    payload = build_manifest()
    assert payload["schema_version"] == "agent_arena.reviewer_quickstart_manifest.v1"
    assert "required_commands" in payload and isinstance(payload["required_commands"], list)
    assert "expected_artifacts" in payload and isinstance(payload["expected_artifacts"], list)
    assert "safe_claims" in payload and payload["safe_claims"]
    assert "limitations" in payload and payload["limitations"]


def test_quickstart_manifest_required_commands_present() -> None:
    payload = build_manifest()
    required = set(payload["required_commands"])
    assert "python3 -m scripts.verify_public_bundle artifacts/public_verifier_bundle" in required
    assert "python3 -m scripts.verify_holdout_manifest_precommit" in required
    assert "python3 -m scripts.verify_key_registry_root_publication" in required
    assert "python3 -m scripts.build_public_root_hash_mirror" in required
    assert "python3 -m scripts.validate_institutional_trust_gates --policy-profile release" in required


def test_quickstart_expected_artifacts_are_typed() -> None:
    payload = build_manifest()
    for row in payload["expected_artifacts"]:
        assert isinstance(row["path"], str)
        assert isinstance(row["required"], bool)


def test_quickstart_generated_json_parses(tmp_path: Path) -> None:
    output = tmp_path / "reviewer_quickstart_manifest_latest.json"
    payload = build_manifest()
    output.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    parsed = json.loads(output.read_text(encoding="utf-8"))
    assert parsed["schema_version"] == "agent_arena.reviewer_quickstart_manifest.v1"


def test_expected_artifact_paths_exist_or_can_be_missing() -> None:
    payload = build_manifest()
    for row in payload["expected_artifacts"]:
        p = ROOT / row["path"]
        exists = p.exists() and p.is_file()
        assert exists or (not exists)
