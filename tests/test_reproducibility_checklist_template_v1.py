from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_checklist_template_parses() -> None:
    path = ROOT / "runtime" / "reviewer" / "independent_reproducibility_checklist_template_latest.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_arena.independent_reproducibility_checklist_template.v1"


def test_checklist_required_sections_present() -> None:
    path = ROOT / "runtime" / "reviewer" / "independent_reproducibility_checklist_template_latest.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    ids = {row["id"] for row in payload["sections"]}
    required = {
        "environment_setup",
        "repository_integrity",
        "artifact_presence",
        "public_verifier_bundle",
        "commit_reveal_artifacts",
        "holdout_precommit",
        "key_registry_root",
        "public_root_hash_mirror",
        "release_profile_trust_gate",
    }
    assert required.issubset(ids)


def test_checklist_limitations_present() -> None:
    path = ROOT / "runtime" / "reviewer" / "independent_reproducibility_checklist_template_latest.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert len(payload["mandatory_limitations"]) >= 6


def test_forbidden_claims_do_not_include_audit_certification_as_positive() -> None:
    path = ROOT / "runtime" / "reviewer" / "independent_reproducibility_checklist_template_latest.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    forbidden = set(payload["forbidden_claims"])
    assert "formal audit certification" in forbidden
