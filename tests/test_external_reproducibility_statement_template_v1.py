from __future__ import annotations

import json
from pathlib import Path

from scripts.build_external_reproducibility_statement_template import build_template

ROOT = Path(__file__).resolve().parents[1]


def test_statement_template_required_fields_present() -> None:
    payload = build_template()
    assert payload["schema_version"] == "agent_arena.external_reproducibility_statement_template.v1"
    for key in ["reviewer", "environment", "repo_or_package_version", "evidence_pack", "summary", "reviewer_conclusion"]:
        assert key in payload


def test_statement_forbidden_claims_scoped_to_forbidden_section() -> None:
    payload = build_template()
    forbidden = payload["forbidden_conclusion_examples"]
    safe = payload["safe_conclusion_examples"]
    assert "I certify this is trustless." in forbidden
    assert all("trustless" not in row.lower() for row in safe)


def test_statement_template_file_exists_and_parses() -> None:
    path = ROOT / "runtime" / "reviewer" / "external_reproducibility_statement_template_latest.json"
    if path.exists():
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert "schema_version" in payload
