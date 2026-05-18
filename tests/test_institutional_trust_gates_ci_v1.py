from __future__ import annotations

import json
from pathlib import Path

import scripts.validate_institutional_trust_gates as trust_gates


def test_trust_gates_warn_when_optional_artifacts_missing(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(trust_gates, "ROOT", tmp_path)
    out = trust_gates.validate_trust_gates()
    assert out["status"] in {"WARN", "FAIL"}
    assert any("missing" in row.lower() for row in out["warnings"])


def test_trust_gates_fail_when_token_rewards_enabled(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(trust_gates, "ROOT", tmp_path)
    monkeypatch.setattr(
        trust_gates,
        "get_reward_policy",
        lambda: type("P", (), {"token_rewards_enabled": True, "reward_mode": "NOT_POINTS", "external_payouts_enabled": False})(),
    )
    out = trust_gates.validate_trust_gates()
    assert out["status"] == "FAIL"
    assert any("token reward" in row for row in out["failures"])


def test_trust_gates_fail_on_forbidden_terminology(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(trust_gates, "ROOT", tmp_path)

    def _fake_runner(module: str, args=None):
        if module == "scripts.validate_truthful_terminology":
            return 1, None, "FAIL"
        return 0, {"status": "PASS"}, ""

    monkeypatch.setattr(trust_gates, "_run_python_module", _fake_runner)
    monkeypatch.setattr(
        trust_gates,
        "get_reward_policy",
        lambda: type("P", (), {"token_rewards_enabled": False, "reward_mode": trust_gates.RewardModeV1.DEMO_POINTS_ONLY, "external_payouts_enabled": False})(),
    )
    out = trust_gates.validate_trust_gates()
    assert out["status"] == "FAIL"


def test_trust_gates_fail_when_verifier_bundle_check_fails(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(trust_gates, "ROOT", tmp_path)
    bundle_dir = tmp_path / "artifacts" / "public_verifier_bundle"
    bundle_dir.mkdir(parents=True, exist_ok=True)
    (bundle_dir / "bundle_manifest.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(trust_gates.PublicVerifierBundleManifestV1, "model_validate", staticmethod(lambda payload: payload))

    def _fake_runner(module: str, args=None):
        if module == "scripts.verify_public_bundle":
            return 1, {"status": "FAIL"}, ""
        return 0, {"status": "PASS"}, ""

    monkeypatch.setattr(trust_gates, "_run_python_module", _fake_runner)
    monkeypatch.setattr(
        trust_gates,
        "get_reward_policy",
        lambda: type("P", (), {"token_rewards_enabled": False, "reward_mode": trust_gates.RewardModeV1.DEMO_POINTS_ONLY, "external_payouts_enabled": False})(),
    )
    out = trust_gates.validate_trust_gates()
    assert out["status"] == "FAIL"
    assert any("verifier bundle" in row for row in out["failures"])


def test_trust_gates_pass_with_valid_bundle_and_artifacts(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(trust_gates, "ROOT", tmp_path)
    (tmp_path / "artifacts" / "public_verifier_bundle").mkdir(parents=True, exist_ok=True)
    (tmp_path / "artifacts" / "public_verifier_bundle" / "bundle_manifest.json").write_text("{}", encoding="utf-8")
    (tmp_path / "runtime" / "commit_reveal" / "audit").mkdir(parents=True, exist_ok=True)
    (tmp_path / "runtime" / "commit_reveal" / "commitments_v1.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "runtime" / "commit_reveal" / "reveals_v1.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "runtime" / "provenance").mkdir(parents=True, exist_ok=True)
    (tmp_path / "runtime" / "provenance" / "artifact_provenance_latest.json").write_text(json.dumps({"schema_version": "agent_arena.artifact_provenance_graph.v1", "graph_id": "g", "generated_at": "2026-05-14T00:00:00Z", "graph_hash": "sha256:1", "root_artifact_id": "r", "references": [], "edges": [], "warnings": [], "limitations": []}), encoding="utf-8")
    (tmp_path / "runtime" / "dashboard").mkdir(parents=True, exist_ok=True)
    (tmp_path / "runtime" / "dashboard" / "leaderboard_split_latest.json").write_text(json.dumps({"schema_version": "agent_arena.leaderboard_split_artifact.v1", "generated_at": "2026-05-14T00:00:00Z", "artifact_hash": "sha256:1", "verified_entries": [], "experimental_entries": [], "internal_entries": [], "research_entries": [], "excluded_entries": [], "warnings": [], "limitations": [], "reward_policy_summary": "points-only", "admission_policy_summary": "a", "minimum_sample_policy_summary": "b"}), encoding="utf-8")
    (tmp_path / "artifacts" / "public_leaderboard").mkdir(parents=True, exist_ok=True)
    (tmp_path / "artifacts" / "public_leaderboard" / "public_leaderboard.json").write_text(json.dumps({"entries": []}), encoding="utf-8")

    def _fake_runner(module: str, args=None):
        return 0, {"status": "PASS"}, ""

    monkeypatch.setattr(trust_gates, "_run_python_module", _fake_runner)
    monkeypatch.setattr(trust_gates.PublicVerifierBundleManifestV1, "model_validate", staticmethod(lambda payload: payload))
    monkeypatch.setattr(trust_gates.ArtifactProvenanceGraphV1, "model_validate", staticmethod(lambda payload: payload))
    monkeypatch.setattr(trust_gates.LeaderboardSplitArtifactV1, "model_validate", staticmethod(lambda payload: payload))
    monkeypatch.setattr(
        trust_gates,
        "get_reward_policy",
        lambda: type("P", (), {"token_rewards_enabled": False, "reward_mode": trust_gates.RewardModeV1.DEMO_POINTS_ONLY, "external_payouts_enabled": False})(),
    )
    out = trust_gates.validate_trust_gates()
    assert out["status"] == "PASS"
