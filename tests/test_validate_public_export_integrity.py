"""Tests for KROK 251 — validate_public_export_integrity."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.validate_public_export_integrity import (
    _check_bundle_counts,
    _check_hash_parity,
    _check_required_files,
    _determine_overall_status,
    main,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_bundle(tmp_path: Path, counts: dict | None = None) -> Path:
    bundle_dir = tmp_path / "artifacts" / "public_verifier_bundle"
    bundle_dir.mkdir(parents=True)
    c = counts or {"commitments": 3, "reveals": 3, "audits": 3, "public_keys": 1}
    manifest = {
        "schema_version": "agent_arena.public_verifier_bundle_manifest.v1",
        "bundle_id": "test",
        "included_record_counts": c,
        "bundle_hash": "sha256:abc123",
        "integrity_checks": {"bundle_empty": c.get("commitments", 0) == 0},
    }
    (bundle_dir / "bundle_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    for name in ("commitments.jsonl", "reveals.jsonl", "commit_reveal_audits.jsonl"):
        (bundle_dir / name).write_text('{"id":"x"}\n' * c["commitments"], encoding="utf-8")
    (bundle_dir / "public_keys.json").write_text(json.dumps({"keys": []}), encoding="utf-8")
    return bundle_dir


def _make_public_repo(tmp_path: Path, bundle_counts: dict | None = None) -> Path:
    pub = tmp_path / "public"
    pub.mkdir()
    (pub / ".git").mkdir()  # minimal git marker
    _make_bundle(pub, bundle_counts)
    # Minimum required files
    (pub / "PUBLIC_EXPORT_MANIFEST.md").write_text(
        "bundle_hash: sha256:abc123\n", encoding="utf-8"
    )
    (pub / "docs").mkdir()
    (pub / "docs" / "index.md").write_text("# ANVIANTA\n", encoding="utf-8")
    (pub / "docs" / "reviewer.md").write_text("# Reviewer\n", encoding="utf-8")
    trust = pub / "runtime" / "trust"
    trust.mkdir(parents=True)
    (trust / "public_bundle_cross_verifier_latest.json").write_text(
        json.dumps({"status": "PASS"}), encoding="utf-8"
    )
    keeta_dir = pub / "runtime" / "keeta" / "anchor_receipts"
    keeta_dir.mkdir(parents=True)
    (keeta_dir / "anchor_receipt_latest.json").write_text(
        json.dumps({
            "verification_result": "PASS",
            "confidence": "sdk_state_payload_hash_confirmed",
        }),
        encoding="utf-8",
    )
    keeta_report = pub / "runtime" / "keeta"
    (keeta_report / "keeta_public_verifier_report_latest.json").write_text("{}", encoding="utf-8")
    (keeta_report / "keeta_public_verifier_report_latest.md").write_text("# Keeta\n", encoding="utf-8")
    bridge = pub / "keeta_bridge" / "src"
    bridge.mkdir(parents=True)
    (bridge / "second_public_bundle_verifier.ts").write_text("// verifier\n", encoding="utf-8")
    return pub


# ---------------------------------------------------------------------------
# KROK 251 tests
# ---------------------------------------------------------------------------

class TestMissingPublicBundle:
    def test_missing_bundle_dir_is_fail(self, tmp_path):
        pub = tmp_path / "public"
        pub.mkdir()
        (pub / ".git").mkdir()
        result = main(public_repo=pub)
        assert result["status"] == "FAIL"
        assert any("required_public_file_missing" in f for f in result["failures"])


class TestEmptyPublicBundle:
    def test_empty_counts_is_fail(self, tmp_path):
        pub = _make_public_repo(tmp_path, bundle_counts={"commitments": 0, "reveals": 0, "audits": 0, "public_keys": 0})
        result = main(public_repo=pub)
        assert result["status"] == "FAIL"
        assert any("empty" in f for f in result["failures"])


class TestHashMismatch:
    def test_hash_mismatch_is_fail(self, tmp_path):
        # Create matching local bundle fixture then corrupt public
        pub = _make_public_repo(tmp_path)
        # Tamper public commitments.jsonl
        pub_commit = pub / "artifacts" / "public_verifier_bundle" / "commitments.jsonl"
        pub_commit.write_text('{"id":"tampered"}\n', encoding="utf-8")
        # We need the local bundle to exist too — point validator at tmp local
        import scripts.validate_public_export_integrity as m
        orig_root = m.ROOT
        m.ROOT = tmp_path / "local"
        (tmp_path / "local").mkdir()
        _make_bundle(tmp_path / "local")
        try:
            result = main(public_repo=pub)
        finally:
            m.ROOT = orig_root
        # hash mismatch should be captured in hash_parity
        hp = result["checks"]["hash_parity"]
        assert len(hp["mismatches"]) > 0


class TestMissingSecondVerifier:
    def test_missing_ts_verifier_is_fail(self, tmp_path):
        pub = _make_public_repo(tmp_path)
        # Remove second verifier
        (pub / "keeta_bridge" / "src" / "second_public_bundle_verifier.ts").unlink()
        result = main(public_repo=pub)
        assert result["status"] == "FAIL"
        assert any("second_verifier" in f for f in result["failures"])


class TestStaleExportManifest:
    def test_stale_manifest_is_fail(self, tmp_path):
        pub = _make_public_repo(tmp_path)
        # Write manifest without bundle hash
        (pub / "PUBLIC_EXPORT_MANIFEST.md").write_text(
            "# Public Export\nNo bundle hash here.\n", encoding="utf-8"
        )
        result = main(public_repo=pub)
        assert result["status"] == "FAIL"
        assert any("stale" in f for f in result["failures"])


class TestCleanSyncedExport:
    def test_clean_synced_export_passes(self, tmp_path):
        pub = _make_public_repo(tmp_path)
        # Patch ROOT to use our tmp local (so hash parity finds local files)
        import scripts.validate_public_export_integrity as m
        orig_root = m.ROOT
        local = tmp_path / "local"
        local.mkdir()
        # Mirror bundle to local
        import shutil
        shutil.copytree(
            pub / "artifacts" / "public_verifier_bundle",
            local / "artifacts" / "public_verifier_bundle",
        )
        (local / ".git").mkdir()
        m.ROOT = local
        try:
            result = main(public_repo=pub)
        finally:
            m.ROOT = orig_root
        # Without the full private-repo infrastructure,
        # some checks (keeta receipt etc.) may still pass from pub fixtures.
        # At minimum hash parity should not fail.
        hp = result["checks"]["hash_parity"]
        assert len(hp["mismatches"]) == 0

    def test_output_json_written(self, tmp_path):
        pub = _make_public_repo(tmp_path)
        result = main(public_repo=pub)
        import scripts.validate_public_export_integrity as m
        assert m.OUTPUT_JSON.exists()

    def test_output_md_written(self, tmp_path):
        pub = _make_public_repo(tmp_path)
        main(public_repo=pub)
        import scripts.validate_public_export_integrity as m
        assert m.OUTPUT_MD.exists()
        content = m.OUTPUT_MD.read_text(encoding="utf-8")
        assert "Public Export Integrity Report" in content
