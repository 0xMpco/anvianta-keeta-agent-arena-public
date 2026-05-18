from __future__ import annotations

from pathlib import Path

from scripts.build_commit_reveal_artifacts import run as build_cr
from scripts.build_public_verifier_bundle import run as build_bundle


def test_public_verifier_bundle_generator_writes_latest(tmp_path: Path) -> None:
    decisions = tmp_path / "runtime" / "decisions"
    decisions.mkdir(parents=True)
    decisions_file = decisions / "decisions_v1.jsonl"
    decisions_file.write_text(
        '{"record_version":"agent_arena.decision_record.v1","decision":{"schema_version":"agent_arena.agent_decision.v1","agent_id":"sample_agent_no_trade","context_id":"ctx_test_1","action":"NO_TRADE","confidence":0.8,"target_exposure":0.0,"reasoning":"demo","feature_refs_used":[],"created_at":"2026-01-01T00:00:00Z","sdk_version":"0.2.0","signing_algorithm":"LEGACY_UNSIGNED_DEMO_ONLY"}}\n',
        encoding="utf-8",
    )
    commit_dir = tmp_path / "runtime" / "commit_reveal"
    build_cr(decision_paths=[decisions_file], output_dir=commit_dir, round_id="round_test")

    result = build_bundle(
        round_id="round_test",
        context_window_id=None,
        commitments_path=commit_dir / "commitments_v1.jsonl",
        reveals_path=commit_dir / "reveals_v1.jsonl",
        audit_dir=commit_dir / "audit",
        registry_path=tmp_path / "runtime" / "identity" / "public_key_registry_v1.json",
        output_dir=tmp_path / "runtime" / "public_verifier_bundles",
        artifact_dir=tmp_path / "artifacts" / "public_verifier_bundle",
    )
    assert result["status"] == "OK"
    assert (tmp_path / "runtime" / "public_verifier_bundles" / "latest" / "bundle_manifest.json").exists()
