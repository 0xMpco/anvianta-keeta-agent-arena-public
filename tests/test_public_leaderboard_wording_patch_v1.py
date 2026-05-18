from __future__ import annotations

import json
from pathlib import Path

from scripts.build_public_leaderboard_wording_audit import build_wording_audit

ROOT = Path(__file__).resolve().parents[1]


def test_wording_patch_doc_exists() -> None:
    path = ROOT / "docs" / "leaderboard" / "PUBLIC_LEADERBOARD_WORDING_PATCH_V1.md"
    assert path.exists()


def test_arena_page_copy_uses_verified_eligible_wording() -> None:
    path = ROOT / "frontend" / "src" / "pages" / "ArenaPage.jsx"
    text = path.read_text(encoding="utf-8")
    assert "verified-eligible" in text


def test_wording_audit_payload_shape() -> None:
    payload = build_wording_audit()
    assert payload["schema_version"] == "agent_arena.public_leaderboard_wording_audit.v1"
    assert "blocking_hits" in payload


def test_wording_audit_artifact_json_parses(tmp_path: Path) -> None:
    out = tmp_path / "audit.json"
    payload = build_wording_audit()
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    parsed = json.loads(out.read_text(encoding="utf-8"))
    assert parsed["schema_version"] == "agent_arena.public_leaderboard_wording_audit.v1"
