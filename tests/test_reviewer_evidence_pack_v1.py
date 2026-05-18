from __future__ import annotations

import json
from pathlib import Path

from agent_arena.proof.evidence_pack import SourceArtifact, build_evidence_pack, verify_evidence_pack

ROOT = Path(__file__).resolve().parents[1]


def test_evidence_pack_build_and_manifest_parse(tmp_path: Path) -> None:
    out_dir = ROOT / "runtime" / "evidence_packs" / "_pytest_evidence_pack_a"
    result = build_evidence_pack(output_dir=out_dir, generated_at="2026-05-14T00:00:00Z")
    manifest = json.loads((out_dir / "evidence_pack_manifest.json").read_text(encoding="utf-8"))
    assert result["status"] in {"PASS", "WARN"}
    assert manifest["schema_version"] == "agent_arena.reviewer_evidence_pack_manifest.v1"


def test_evidence_pack_aggregate_hash_stable_for_same_content(tmp_path: Path) -> None:
    a = ROOT / "runtime" / "evidence_packs" / "_pytest_evidence_pack_b1"
    b = ROOT / "runtime" / "evidence_packs" / "_pytest_evidence_pack_b2"
    ra = build_evidence_pack(output_dir=a, generated_at="2026-05-14T00:00:00Z")
    rb = build_evidence_pack(output_dir=b, generated_at="2026-05-14T00:00:00Z")
    assert ra["aggregate_evidence_pack_hash"] == rb["aggregate_evidence_pack_hash"]


def test_evidence_pack_verification_fails_on_tamper(tmp_path: Path) -> None:
    out_dir = ROOT / "runtime" / "evidence_packs" / "_pytest_evidence_pack_c"
    build_evidence_pack(output_dir=out_dir, generated_at="2026-05-14T00:00:00Z")
    manifest = json.loads((out_dir / "evidence_pack_manifest.json").read_text(encoding="utf-8"))
    if manifest["included_files"]:
        rel = manifest["included_files"][0]["pack_relative_path"]
        (out_dir / rel).write_text("tampered\n", encoding="utf-8")
        verify = verify_evidence_pack(evidence_pack_dir=out_dir)
        assert verify["status"] == "FAIL"


def test_evidence_pack_verification_reports_missing_file(tmp_path: Path) -> None:
    out_dir = ROOT / "runtime" / "evidence_packs" / "_pytest_evidence_pack_d"
    build_evidence_pack(output_dir=out_dir, generated_at="2026-05-14T00:00:00Z")
    manifest = json.loads((out_dir / "evidence_pack_manifest.json").read_text(encoding="utf-8"))
    if manifest["included_files"]:
        rel = manifest["included_files"][0]["pack_relative_path"]
        (out_dir / rel).unlink(missing_ok=True)
        verify = verify_evidence_pack(evidence_pack_dir=out_dir)
        assert verify["status"] == "FAIL"


def test_optional_keeta_receipt_missing_does_not_fail(tmp_path: Path) -> None:
    required_path = ROOT / "runtime" / "evidence_packs" / "_pytest_required_source.json"
    required_path.parent.mkdir(parents=True, exist_ok=True)
    required_path.write_text("{\"ok\":true}\n", encoding="utf-8")
    out_dir = ROOT / "runtime" / "evidence_packs" / "_pytest_evidence_pack_optional_missing"
    source = [
        SourceArtifact("required_a", "runtime/evidence_packs/_pytest_required_source.json", required=True),
        SourceArtifact("keeta_receipt_optional", "runtime/keeta/anchor_receipts/anchor_receipt_latest.json", required=False),
    ]
    result = build_evidence_pack(
        output_dir=out_dir,
        generated_at="2026-05-14T00:00:00Z",
        source_artifacts=source,
    )
    assert result["status"] == "PASS"


def test_optional_keeta_receipt_included_when_present(tmp_path: Path) -> None:
    required_path = ROOT / "runtime" / "evidence_packs" / "_pytest_required_source.json"
    required_path.parent.mkdir(parents=True, exist_ok=True)
    required_path.write_text("{\"ok\":true}\n", encoding="utf-8")
    # Use an isolated fixture path; the canonical anchor_receipt_latest.json
    # is real release evidence and must never be clobbered by tests.
    receipt_rel = "runtime/evidence_packs/_pytest_keeta_receipt_fixture.json"
    receipt_path = ROOT / receipt_rel
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text("{\"status\":\"PASS\"}\n", encoding="utf-8")
    out_dir = ROOT / "runtime" / "evidence_packs" / "_pytest_evidence_pack_optional_present"
    source = [
        SourceArtifact("required_a", "runtime/evidence_packs/_pytest_required_source.json", required=True),
        SourceArtifact("keeta_receipt_optional", receipt_rel, required=False),
    ]
    result = build_evidence_pack(
        output_dir=out_dir,
        generated_at="2026-05-14T00:00:00Z",
        source_artifacts=source,
    )
    assert result["status"] == "PASS"
    manifest = json.loads((out_dir / "evidence_pack_manifest.json").read_text(encoding="utf-8"))
    assert any(row.get("logical_name") == "keeta_receipt_optional" for row in manifest["included_files"])
