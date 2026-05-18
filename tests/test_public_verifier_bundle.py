from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from agent_arena.identity.ed25519_keys import generate_ed25519_keypair
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.identity.signing import sign_decision_payload
from agent_arena.kernel.commit_reveal import CommitRevealStorageV1, build_commitment, build_reveal, verify_reveal_against_commitment
from agent_arena.proof.commit_reveal_audit import build_commit_reveal_audit_artifact
from agent_arena.proof.public_verifier_bundle import build_public_verifier_bundle, compute_bundle_hash, write_public_verifier_bundle
from scripts.verify_public_bundle import verify_bundle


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


def _seed_bundle_source(tmp_path: Path) -> tuple[Path, Path, Path, Path, str]:
    keys = generate_ed25519_keypair()
    registry_path = tmp_path / "runtime" / "identity" / "public_key_registry_v1.json"
    registry = PublicKeyRegistry(registry_path)
    registry.register(agent_id="agent_sig_test", public_key_id="pk-ed25519-1", public_key=keys["public_key"])

    payload = _signed_payload(private_key=keys["private_key"], public_key_id="pk-ed25519-1")
    storage = CommitRevealStorageV1(tmp_path / "runtime" / "commit_reveal")
    now = datetime.now(UTC).replace(microsecond=0)
    commitment = build_commitment(
        storage=storage,
        agent_id="agent_sig_test",
        public_key_id="pk-ed25519-1",
        round_id="round_bundle",
        context_window_id="ctxw_bundle",
        decision_payload=payload,
        nonce="nonce-12345",
        commit_deadline=now + timedelta(minutes=1),
        reveal_deadline=now + timedelta(minutes=2),
        now=now,
    )
    reveal = build_reveal(
        commitment_id=commitment.commitment_id,
        agent_id="agent_sig_test",
        round_id="round_bundle",
        context_window_id="ctxw_bundle",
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
    audit = build_commit_reveal_audit_artifact(commitment=commitment, reveal=reveal, verification_result=verification)
    audit_dir = tmp_path / "runtime" / "commit_reveal" / "audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    (audit_dir / f"{commitment.commitment_id}.json").write_text(json.dumps(audit.model_dump(mode="json"), ensure_ascii=True), encoding="utf-8")

    return storage.commitments_path, storage.reveals_path, audit_dir, registry_path, commitment.commitment_id


def test_bundle_export_creates_required_files(tmp_path: Path) -> None:
    commitments, reveals, audits, registry_path, _ = _seed_bundle_source(tmp_path)
    manifest, content = build_public_verifier_bundle(
        round_id="round_bundle",
        context_window_id="ctxw_bundle",
        public_key_registry_path=registry_path,
        commitments_path=commitments,
        reveals_path=reveals,
        audit_dir=audits,
    )
    bundle_dir = write_public_verifier_bundle(base_dir=tmp_path / "runtime" / "public_verifier_bundles", manifest=manifest, content=content)
    required = {
        "bundle_manifest.json",
        "commitments.jsonl",
        "reveals.jsonl",
        "commit_reveal_audits.jsonl",
        "public_keys.json",
        "verification_summary.json",
        "README.md",
    }
    assert required.issubset({p.name for p in bundle_dir.iterdir()})


def test_bundle_hash_deterministic(tmp_path: Path) -> None:
    commitments, reveals, audits, registry_path, _ = _seed_bundle_source(tmp_path)
    manifest, _ = build_public_verifier_bundle(
        round_id="round_bundle",
        context_window_id="ctxw_bundle",
        public_key_registry_path=registry_path,
        commitments_path=commitments,
        reveals_path=reveals,
        audit_dir=audits,
    )
    assert compute_bundle_hash(manifest) == manifest.bundle_hash


def test_verifier_passes_valid_bundle(tmp_path: Path) -> None:
    commitments, reveals, audits, registry_path, _ = _seed_bundle_source(tmp_path)
    manifest, content = build_public_verifier_bundle(
        round_id="round_bundle",
        context_window_id="ctxw_bundle",
        public_key_registry_path=registry_path,
        commitments_path=commitments,
        reveals_path=reveals,
        audit_dir=audits,
    )
    bundle_dir = write_public_verifier_bundle(base_dir=tmp_path / "runtime" / "public_verifier_bundles", manifest=manifest, content=content)
    result = verify_bundle(bundle_dir)
    assert result["status"] == "PASS"
    assert result["checked_counts"] == {"commitments": 1, "reveals": 1, "audits": 1}
    assert result["limitations"]


def test_verifier_fails_empty_bundle(tmp_path: Path) -> None:
    keys = generate_ed25519_keypair()
    registry_path = tmp_path / "runtime" / "identity" / "public_key_registry_v1.json"
    registry = PublicKeyRegistry(registry_path)
    registry.register(agent_id="agent_sig_test", public_key_id="pk-ed25519-1", public_key=keys["public_key"])
    commit_dir = tmp_path / "runtime" / "commit_reveal"
    commit_dir.mkdir(parents=True)
    commitments = commit_dir / "commitments_v1.jsonl"
    reveals = commit_dir / "reveals_v1.jsonl"
    commitments.write_text("", encoding="utf-8")
    reveals.write_text("", encoding="utf-8")
    audit_dir = commit_dir / "audit"
    audit_dir.mkdir()
    manifest, content = build_public_verifier_bundle(
        round_id="round_missing",
        context_window_id=None,
        public_key_registry_path=registry_path,
        commitments_path=commitments,
        reveals_path=reveals,
        audit_dir=audit_dir,
    )
    bundle_dir = write_public_verifier_bundle(base_dir=tmp_path / "runtime" / "public_verifier_bundles", manifest=manifest, content=content)
    result = verify_bundle(bundle_dir)
    assert result["status"] == "FAIL"
    assert any(row["reason"] == "empty_commitment_set" for row in result["failures"])


def test_verifier_fails_tampered_commitment(tmp_path: Path) -> None:
    commitments, reveals, audits, registry_path, _ = _seed_bundle_source(tmp_path)
    manifest, content = build_public_verifier_bundle(
        round_id="round_bundle",
        context_window_id="ctxw_bundle",
        public_key_registry_path=registry_path,
        commitments_path=commitments,
        reveals_path=reveals,
        audit_dir=audits,
    )
    bundle_dir = write_public_verifier_bundle(base_dir=tmp_path / "runtime" / "public_verifier_bundles", manifest=manifest, content=content)
    rows = [json.loads(line) for line in (bundle_dir / "commitments.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    rows[0]["commitment_hash"] = "sha256:" + "1" * 64
    (bundle_dir / "commitments.jsonl").write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    result = verify_bundle(bundle_dir)
    assert result["status"] == "FAIL"


def test_verifier_fails_tampered_public_key(tmp_path: Path) -> None:
    commitments, reveals, audits, registry_path, _ = _seed_bundle_source(tmp_path)
    manifest, content = build_public_verifier_bundle(
        round_id="round_bundle",
        context_window_id="ctxw_bundle",
        public_key_registry_path=registry_path,
        commitments_path=commitments,
        reveals_path=reveals,
        audit_dir=audits,
    )
    bundle_dir = write_public_verifier_bundle(base_dir=tmp_path / "runtime" / "public_verifier_bundles", manifest=manifest, content=content)
    pk = json.loads((bundle_dir / "public_keys.json").read_text(encoding="utf-8"))
    pk["keys"][0]["public_key"] = "A" * 44
    (bundle_dir / "public_keys.json").write_text(json.dumps(pk), encoding="utf-8")
    result = verify_bundle(bundle_dir)
    assert result["status"] == "FAIL"


def test_verifier_fails_tampered_audit_artifact(tmp_path: Path) -> None:
    commitments, reveals, audits, registry_path, _ = _seed_bundle_source(tmp_path)
    manifest, content = build_public_verifier_bundle(
        round_id="round_bundle",
        context_window_id="ctxw_bundle",
        public_key_registry_path=registry_path,
        commitments_path=commitments,
        reveals_path=reveals,
        audit_dir=audits,
    )
    bundle_dir = write_public_verifier_bundle(base_dir=tmp_path / "runtime" / "public_verifier_bundles", manifest=manifest, content=content)
    rows = [json.loads(line) for line in (bundle_dir / "commit_reveal_audits.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    rows[0]["artifact_hash"] = "sha256:" + "0" * 64
    (bundle_dir / "commit_reveal_audits.jsonl").write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    result = verify_bundle(bundle_dir)
    assert result["status"] == "FAIL"


def test_verifier_output_includes_limitations(tmp_path: Path) -> None:
    commitments, reveals, audits, registry_path, _ = _seed_bundle_source(tmp_path)
    manifest, content = build_public_verifier_bundle(
        round_id="round_bundle",
        context_window_id="ctxw_bundle",
        public_key_registry_path=registry_path,
        commitments_path=commitments,
        reveals_path=reveals,
        audit_dir=audits,
    )
    bundle_dir = write_public_verifier_bundle(base_dir=tmp_path / "runtime" / "public_verifier_bundles", manifest=manifest, content=content)
    result = verify_bundle(bundle_dir)
    assert isinstance(result.get("limitations"), list)
    assert len(result["limitations"]) > 0


def test_bundle_manifest_includes_points_only_warning(tmp_path: Path) -> None:
    commitments, reveals, audits, registry_path, _ = _seed_bundle_source(tmp_path)
    manifest, _content = build_public_verifier_bundle(
        round_id="round_bundle",
        context_window_id="ctxw_bundle",
        public_key_registry_path=registry_path,
        commitments_path=commitments,
        reveals_path=reveals,
        audit_dir=audits,
    )
    assert any("DEMO_POINTS_ONLY" in warning for warning in manifest.warnings)
