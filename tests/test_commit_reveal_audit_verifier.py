from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from agent_arena.contracts.commit_reveal_audit import CommitRevealAuditArtifactV1
from agent_arena.identity.ed25519_keys import generate_ed25519_keypair
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.identity.signing import sign_decision_payload
from agent_arena.kernel.commit_reveal import CommitRevealStorageV1, build_commitment, build_reveal, verify_reveal_against_commitment
from agent_arena.proof.commit_reveal_audit import (
    build_commit_reveal_audit_artifact,
    compute_commit_reveal_audit_artifact_hash,
    write_commit_reveal_audit_artifact,
)
from scripts.verify_commit_reveal_artifacts import main as verify_cli_main
from scripts.verify_commit_reveal_artifacts import verify_artifacts


def _signed_payload(*, private_key: str, public_key_id: str) -> dict[str, object]:
    payload: dict[str, object] = {
        "schema_version": "agent_arena.agent_decision.v1",
        "agent_id": "agent_sig_test",
        "context_id": "ctx_1234567890abcdef",
        "action": "LONG",
        "confidence": 0.73,
        "target_exposure": 0.25,
        "reasoning": "Replay-consistent long setup.",
        "feature_refs_used": ["canonical_trend_label"],
        "created_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
    }
    payload.update(sign_decision_payload(decision_payload=payload, private_key_b64=private_key, public_key_id=public_key_id))
    return payload


def _materialize(tmp_path: Path) -> tuple[Path, Path, Path]:
    keys = generate_ed25519_keypair()
    registry = PublicKeyRegistry(tmp_path / "registry.json")
    registry.register(agent_id="agent_sig_test", public_key_id="pk-ed25519-1", public_key=keys["public_key"])
    payload = _signed_payload(private_key=keys["private_key"], public_key_id="pk-ed25519-1")

    storage = CommitRevealStorageV1(tmp_path / "runtime" / "commit_reveal")
    now = datetime.now(UTC).replace(microsecond=0)
    commitment = build_commitment(
        storage=storage,
        agent_id="agent_sig_test",
        public_key_id="pk-ed25519-1",
        round_id="round_001",
        context_window_id="ctxw_001",
        decision_payload=payload,
        nonce="nonce-12345",
        commit_deadline=now + timedelta(minutes=1),
        reveal_deadline=now + timedelta(minutes=2),
        now=now,
    )
    reveal = build_reveal(
        commitment_id=commitment.commitment_id,
        agent_id="agent_sig_test",
        round_id="round_001",
        context_window_id="ctxw_001",
        decision_payload=payload,
        nonce="nonce-12345",
    )
    verification = verify_reveal_against_commitment(
        storage=storage,
        reveal=reveal,
        registry=registry,
        allow_legacy_unsigned_demo_only=False,
        external_mode=True,
    )
    artifact = build_commit_reveal_audit_artifact(
        commitment=commitment,
        reveal=reveal,
        verification_result=verification,
    )
    audit_dir = tmp_path / "runtime" / "commit_reveal" / "audit"
    write_commit_reveal_audit_artifact(artifact=artifact, output_dir=audit_dir)
    return storage.commitments_path, storage.reveals_path, audit_dir


def test_audit_artifact_hash_deterministic(tmp_path: Path) -> None:
    _commitments, _reveals, audit_dir = _materialize(tmp_path)
    artifact_data = json.loads(next(audit_dir.glob("*.json")).read_text(encoding="utf-8"))
    artifact = CommitRevealAuditArtifactV1.model_validate(artifact_data)
    assert compute_commit_reveal_audit_artifact_hash(artifact) == artifact_data["artifact_hash"]


def test_verifier_passes_valid_artifact(tmp_path: Path) -> None:
    commitments, reveals, audit_dir = _materialize(tmp_path)
    summary = verify_artifacts(commitments_path=commitments, reveals_path=reveals, audit_path=audit_dir)
    assert summary["status"] == "PASS"
    assert summary["failed"] == 0


def test_verifier_fails_tampered_audit_artifact(tmp_path: Path) -> None:
    commitments, reveals, audit_dir = _materialize(tmp_path)
    audit_file = next(audit_dir.glob("*.json"))
    tampered = json.loads(audit_file.read_text(encoding="utf-8"))
    tampered["failure_reason"] = "tampered"
    audit_file.write_text(json.dumps(tampered, ensure_ascii=True), encoding="utf-8")
    summary = verify_artifacts(commitments_path=commitments, reveals_path=reveals, audit_path=audit_dir)
    assert summary["status"] == "FAIL"
    assert any("tampered" in row["reason"] for row in summary["failures"])


def test_verifier_fails_mismatched_commitment_hash(tmp_path: Path) -> None:
    commitments, reveals, audit_dir = _materialize(tmp_path)
    audit_file = next(audit_dir.glob("*.json"))
    bad = json.loads(audit_file.read_text(encoding="utf-8"))
    bad["commitment_hash"] = "sha256:" + "0" * 64
    audit_file.write_text(json.dumps(bad, ensure_ascii=True), encoding="utf-8")
    summary = verify_artifacts(commitments_path=commitments, reveals_path=reveals, audit_path=audit_dir)
    assert summary["status"] == "FAIL"
    assert any("commitment hash" in row["reason"] for row in summary["failures"])


def test_verifier_fails_mismatched_reveal_payload(tmp_path: Path) -> None:
    commitments, reveals, audit_dir = _materialize(tmp_path)
    audit_file = next(audit_dir.glob("*.json"))
    bad = json.loads(audit_file.read_text(encoding="utf-8"))
    bad["reveal_payload_hash"] = "sha256:" + "1" * 64
    audit_file.write_text(json.dumps(bad, ensure_ascii=True), encoding="utf-8")
    summary = verify_artifacts(commitments_path=commitments, reveals_path=reveals, audit_path=audit_dir)
    assert summary["status"] == "FAIL"
    assert any("reveal payload hash" in row["reason"] for row in summary["failures"])


def test_cli_json_output_includes_status_and_counts(tmp_path: Path, monkeypatch, capsys) -> None:
    commitments, reveals, audit_dir = _materialize(tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        [
            "verify_commit_reveal_artifacts.py",
            "--commitments",
            str(commitments),
            "--reveals",
            str(reveals),
            "--audit",
            str(audit_dir),
        ],
    )
    exit_code = verify_cli_main()
    captured = capsys.readouterr().out.strip()
    payload = json.loads(captured)
    assert exit_code == 0
    assert "status" in payload
    assert "checked" in payload
    assert "failed" in payload
