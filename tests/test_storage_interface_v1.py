from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from agent_arena.identity.ed25519_keys import generate_ed25519_keypair
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.identity.signing import sign_decision_payload
from agent_arena.kernel.commit_reveal import CommitRevealStorageV1, build_commitment, build_reveal, verify_reveal_against_commitment
from agent_arena.proof.commit_reveal_audit import build_commit_reveal_audit_artifact, write_commit_reveal_audit_artifact
from agent_arena.storage.exceptions import StoragePathTraversalError
from agent_arena.storage.local_jsonl import LocalFileStorage


def test_append_and_read_jsonl(tmp_path: Path) -> None:
    storage = LocalFileStorage(tmp_path)
    storage.append_jsonl("rows.jsonl", {"a": 1})
    storage.append_jsonl("rows.jsonl", {"b": 2})
    rows = storage.read_jsonl("rows.jsonl")
    assert rows == [{"a": 1}, {"b": 2}]


def test_atomic_write_json_and_read(tmp_path: Path) -> None:
    storage = LocalFileStorage(tmp_path)
    storage.atomic_write_json("state.json", {"status": "ok"})
    assert storage.read_json("state.json") == {"status": "ok"}


def test_path_traversal_rejected(tmp_path: Path) -> None:
    storage = LocalFileStorage(tmp_path)
    try:
        storage.write_json("../escape.json", {"x": 1})
    except StoragePathTraversalError:
        pass
    else:
        raise AssertionError("expected path traversal rejection")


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


def test_commit_reveal_storage_uses_storage_interface(tmp_path: Path) -> None:
    keys = generate_ed25519_keypair()
    registry = PublicKeyRegistry(tmp_path / "registry.json")
    registry.register(agent_id="agent_sig_test", public_key_id="pk-ed25519-1", public_key=keys["public_key"])
    payload = _signed_payload(private_key=keys["private_key"], public_key_id="pk-ed25519-1")

    local_storage = LocalFileStorage(tmp_path / "runtime" / "commit_reveal")
    storage = CommitRevealStorageV1(tmp_path / "runtime" / "commit_reveal", storage=local_storage)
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
    result = verify_reveal_against_commitment(
        storage=storage,
        reveal=reveal,
        registry=registry,
        allow_legacy_unsigned_demo_only=False,
        external_mode=True,
    )
    assert result.status.value == "PASS"


def test_audit_writer_uses_storage_interface(tmp_path: Path) -> None:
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
    out = write_commit_reveal_audit_artifact(
        artifact=artifact,
        output_dir=tmp_path / "runtime" / "commit_reveal" / "audit",
        storage=LocalFileStorage(tmp_path / "runtime" / "commit_reveal" / "audit"),
    )
    assert out.exists()
