from __future__ import annotations

import json
from pathlib import Path

import scripts.validate_institutional_trust_gates as trust_gates


def test_developer_policy_warns_missing_artifacts(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(trust_gates, "ROOT", tmp_path)
    monkeypatch.setattr(
        trust_gates,
        "get_reward_policy",
        lambda: type("P", (), {"token_rewards_enabled": False, "reward_mode": trust_gates.RewardModeV1.DEMO_POINTS_ONLY, "external_payouts_enabled": False})(),
    )
    monkeypatch.setattr(trust_gates, "_run_python_module", lambda module, args=None: (0, {"status": "PASS"}, ""))
    out = trust_gates.validate_trust_gates(policy_profile="developer")
    assert out["policy_profile"] == "developer"
    assert out["status"] in {"WARN", "PASS"}
    assert out["missing_required_artifacts"] == []
    assert out["release_profile_pass_claim"] is False


def test_release_policy_fails_when_required_artifacts_missing(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(trust_gates, "ROOT", tmp_path)
    monkeypatch.setattr(
        trust_gates,
        "get_reward_policy",
        lambda: type("P", (), {"token_rewards_enabled": False, "reward_mode": trust_gates.RewardModeV1.DEMO_POINTS_ONLY, "external_payouts_enabled": False})(),
    )
    monkeypatch.setattr(trust_gates, "_run_python_module", lambda module, args=None: (0, {"status": "PASS"}, ""))
    out = trust_gates.validate_trust_gates(policy_profile="release")
    assert out["policy_profile"] == "release"
    assert out["status"] == "FAIL"
    assert len(out["missing_required_artifacts"]) > 0


def test_release_policy_passes_required_artifacts_and_holdout_fields(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(trust_gates, "ROOT", tmp_path)
    monkeypatch.setattr(
        trust_gates,
        "get_reward_policy",
        lambda: type("P", (), {"token_rewards_enabled": False, "reward_mode": trust_gates.RewardModeV1.DEMO_POINTS_ONLY, "external_payouts_enabled": False})(),
    )

    def _runner(module: str, args=None):
        return 0, {"status": "PASS"}, ""

    monkeypatch.setattr(trust_gates, "_run_python_module", _runner)
    monkeypatch.setattr(trust_gates.PublicVerifierBundleManifestV1, "model_validate", staticmethod(lambda payload: payload))
    monkeypatch.setattr(trust_gates.ArtifactProvenanceGraphV1, "model_validate", staticmethod(lambda payload: payload))
    monkeypatch.setattr(trust_gates.LeaderboardSplitArtifactV1, "model_validate", staticmethod(lambda payload: payload))

    (tmp_path / "artifacts" / "public_verifier_bundle").mkdir(parents=True, exist_ok=True)
    (tmp_path / "artifacts" / "public_verifier_bundle" / "bundle_manifest.json").write_text("{}", encoding="utf-8")
    (tmp_path / "runtime" / "commit_reveal" / "audit").mkdir(parents=True, exist_ok=True)
    (tmp_path / "runtime" / "commit_reveal" / "commitments_v1.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "runtime" / "commit_reveal" / "reveals_v1.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "runtime" / "provenance").mkdir(parents=True, exist_ok=True)
    (tmp_path / "runtime" / "provenance" / "artifact_provenance_latest.json").write_text("{}", encoding="utf-8")
    (tmp_path / "runtime" / "dashboard").mkdir(parents=True, exist_ok=True)
    (tmp_path / "runtime" / "dashboard" / "leaderboard_split_latest.json").write_text("{}", encoding="utf-8")
    (tmp_path / "runtime" / "holdout").mkdir(parents=True, exist_ok=True)
    (tmp_path / "runtime" / "holdout" / "holdout_manifest_v1.json").write_text("{}", encoding="utf-8")
    (tmp_path / "runtime" / "trust").mkdir(parents=True, exist_ok=True)
    (tmp_path / "runtime" / "trust" / "holdout_manifest_precommit_latest.json").write_text("{}", encoding="utf-8")
    (tmp_path / "runtime" / "trust" / "public_root_hash_mirror_latest.json").write_text("{}", encoding="utf-8")
    (tmp_path / "runtime" / "trust" / "key_registry_root_publication_latest.json").write_text("{}", encoding="utf-8")
    (tmp_path / "runtime" / "checkpoints").mkdir(parents=True, exist_ok=True)
    (tmp_path / "runtime" / "checkpoints" / "institutional_trust_checkpoint_2026_05_14.json").write_text("{}", encoding="utf-8")
    (tmp_path / "artifacts" / "public_leaderboard").mkdir(parents=True, exist_ok=True)
    (tmp_path / "artifacts" / "public_leaderboard" / "public_leaderboard.json").write_text(
        json.dumps(
            {
                "entries": [
                    {
                        "holdout_eligible": True,
                        "holdout_status": "VERIFIED_ELIGIBLE",
                        "holdout_manifest_hash": "sha256:" + "a" * 64,
                        "holdout_reason": None,
                        "leaderboard_visibility": "PUBLIC_VERIFIED",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    out = trust_gates.validate_trust_gates(policy_profile="release")
    assert out["status"] == "PASS"
    assert out["release_profile_pass_claim"] is True
