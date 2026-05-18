from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from agent_arena.identity.ed25519_keys import generate_ed25519_keypair
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.identity.signing import sign_decision_payload
from agent_arena.kernel.commit_reveal import (
    CommitRevealError,
    CommitRevealStorageV1,
    build_commitment,
    build_reveal,
    compute_commitment_hash,
    compute_commitment_hash_legacy_v1,
    verify_commitment_record,
    verify_reveal_against_commitment,
)


def _signed_payload(*, private_key: str, public_key_id: str, agent_id: str = "agent_sig_test") -> dict[str, object]:
    payload: dict[str, object] = {
        "schema_version": "agent_arena.agent_decision.v1",
        "agent_id": agent_id,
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


def _setup_registry(tmp_path: Path, *, public_key_id: str = "pk-ed25519-1") -> tuple[PublicKeyRegistry, dict[str, str]]:
    keys = generate_ed25519_keypair()
    registry = PublicKeyRegistry(tmp_path / "registry.json")
    registry.register(agent_id="agent_sig_test", public_key_id=public_key_id, public_key=keys["public_key"])
    return registry, keys


def test_valid_commit_reveal_passes(tmp_path: Path) -> None:
    registry, keys = _setup_registry(tmp_path)
    payload = _signed_payload(private_key=keys["private_key"], public_key_id="pk-ed25519-1")
    storage = CommitRevealStorageV1(tmp_path / "commit_reveal")
    now = datetime.now(UTC).replace(microsecond=0)
    commitment = build_commitment(
        storage=storage,
        agent_id="agent_sig_test",
        public_key_id="pk-ed25519-1",
        round_id="round_001",
        context_window_id="ctxw_001",
        decision_payload=payload,
        nonce="nonce-abc-12345",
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
        nonce="nonce-abc-12345",
        now=now + timedelta(seconds=10),
    )
    result = verify_reveal_against_commitment(
        storage=storage,
        reveal=reveal,
        registry=registry,
        allow_legacy_unsigned_demo_only=True,
        external_mode=True,
    )
    assert result.status.value == "PASS"


def test_reveal_with_wrong_nonce_fails(tmp_path: Path) -> None:
    registry, keys = _setup_registry(tmp_path)
    payload = _signed_payload(private_key=keys["private_key"], public_key_id="pk-ed25519-1")
    storage = CommitRevealStorageV1(tmp_path / "commit_reveal")
    now = datetime.now(UTC).replace(microsecond=0)
    commitment = build_commitment(
        storage=storage,
        agent_id="agent_sig_test",
        public_key_id="pk-ed25519-1",
        round_id="round_001",
        context_window_id="ctxw_001",
        decision_payload=payload,
        nonce="nonce-good",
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
        nonce="nonce-bad",
    )
    result = verify_reveal_against_commitment(
        storage=storage,
        reveal=reveal,
        registry=registry,
        allow_legacy_unsigned_demo_only=True,
        external_mode=True,
    )
    assert result.status.value == "FAIL"
    assert "mismatch" in str(result.failure_reason)


def test_reveal_with_modified_payload_fails(tmp_path: Path) -> None:
    registry, keys = _setup_registry(tmp_path)
    payload = _signed_payload(private_key=keys["private_key"], public_key_id="pk-ed25519-1")
    storage = CommitRevealStorageV1(tmp_path / "commit_reveal")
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
    modified = dict(payload)
    modified["confidence"] = 0.91
    reveal = build_reveal(
        commitment_id=commitment.commitment_id,
        agent_id="agent_sig_test",
        round_id="round_001",
        context_window_id="ctxw_001",
        decision_payload=modified,
        nonce="nonce-12345",
    )
    result = verify_reveal_against_commitment(
        storage=storage,
        reveal=reveal,
        registry=registry,
        allow_legacy_unsigned_demo_only=True,
        external_mode=True,
    )
    assert result.status.value == "FAIL"


def test_reveal_with_wrong_agent_id_fails(tmp_path: Path) -> None:
    registry, keys = _setup_registry(tmp_path)
    payload = _signed_payload(private_key=keys["private_key"], public_key_id="pk-ed25519-1")
    storage = CommitRevealStorageV1(tmp_path / "commit_reveal")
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
        agent_id="agent_other",
        round_id="round_001",
        context_window_id="ctxw_001",
        decision_payload=payload,
        nonce="nonce-12345",
    )
    with pytest.raises(CommitRevealError, match="agent_id mismatch"):
        verify_reveal_against_commitment(
            storage=storage,
            reveal=reveal,
            registry=registry,
            allow_legacy_unsigned_demo_only=True,
            external_mode=True,
        )


def test_reveal_with_wrong_round_id_fails(tmp_path: Path) -> None:
    registry, keys = _setup_registry(tmp_path)
    payload = _signed_payload(private_key=keys["private_key"], public_key_id="pk-ed25519-1")
    storage = CommitRevealStorageV1(tmp_path / "commit_reveal")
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
        round_id="round_999",
        context_window_id="ctxw_001",
        decision_payload=payload,
        nonce="nonce-12345",
    )
    with pytest.raises(CommitRevealError, match="round_id mismatch"):
        verify_reveal_against_commitment(
            storage=storage,
            reveal=reveal,
            registry=registry,
            allow_legacy_unsigned_demo_only=True,
            external_mode=True,
        )


def test_reveal_after_deadline_fails(tmp_path: Path) -> None:
    registry, keys = _setup_registry(tmp_path)
    payload = _signed_payload(private_key=keys["private_key"], public_key_id="pk-ed25519-1")
    storage = CommitRevealStorageV1(tmp_path / "commit_reveal")
    now = datetime.now(UTC).replace(microsecond=0)
    commitment = build_commitment(
        storage=storage,
        agent_id="agent_sig_test",
        public_key_id="pk-ed25519-1",
        round_id="round_001",
        context_window_id="ctxw_001",
        decision_payload=payload,
        nonce="nonce-12345",
        commit_deadline=now + timedelta(seconds=5),
        reveal_deadline=now + timedelta(seconds=10),
        now=now,
    )
    reveal = build_reveal(
        commitment_id=commitment.commitment_id,
        agent_id="agent_sig_test",
        round_id="round_001",
        context_window_id="ctxw_001",
        decision_payload=payload,
        nonce="nonce-12345",
        now=now + timedelta(seconds=11),
    )
    with pytest.raises(CommitRevealError, match="late reveal"):
        verify_reveal_against_commitment(
            storage=storage,
            reveal=reveal,
            registry=registry,
            allow_legacy_unsigned_demo_only=True,
            external_mode=True,
            now=now + timedelta(seconds=11),
        )


def test_duplicate_reveal_fails(tmp_path: Path) -> None:
    registry, keys = _setup_registry(tmp_path)
    payload = _signed_payload(private_key=keys["private_key"], public_key_id="pk-ed25519-1")
    storage = CommitRevealStorageV1(tmp_path / "commit_reveal")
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
    verify_reveal_against_commitment(
        storage=storage,
        reveal=reveal,
        registry=registry,
        allow_legacy_unsigned_demo_only=True,
        external_mode=True,
    )
    with pytest.raises(CommitRevealError, match="duplicate reveal"):
        verify_reveal_against_commitment(
            storage=storage,
            reveal=reveal,
            registry=registry,
            allow_legacy_unsigned_demo_only=True,
            external_mode=True,
        )


def test_unsigned_reveal_decision_fails_in_external_mode(tmp_path: Path) -> None:
    registry, _ = _setup_registry(tmp_path)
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
        "signing_algorithm": "LEGACY_UNSIGNED_DEMO_ONLY",
    }
    storage = CommitRevealStorageV1(tmp_path / "commit_reveal")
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
    with pytest.raises(Exception, match="not allowed in external mode"):
        verify_reveal_against_commitment(
            storage=storage,
            reveal=reveal,
            registry=registry,
            allow_legacy_unsigned_demo_only=True,
            external_mode=True,
        )


def test_signed_decision_with_unknown_key_fails(tmp_path: Path) -> None:
    _registry, keys = _setup_registry(tmp_path)
    payload = _signed_payload(private_key=keys["private_key"], public_key_id="pk-unknown")
    storage = CommitRevealStorageV1(tmp_path / "commit_reveal")
    now = datetime.now(UTC).replace(microsecond=0)
    commitment = build_commitment(
        storage=storage,
        agent_id="agent_sig_test",
        public_key_id="pk-unknown",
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
    with pytest.raises(Exception, match="Unknown public_key_id"):
        verify_reveal_against_commitment(
            storage=storage,
            reveal=reveal,
            registry=PublicKeyRegistry(tmp_path / "empty_registry.json"),
            allow_legacy_unsigned_demo_only=False,
            external_mode=True,
        )


def test_commitment_hash_is_deterministic() -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    digest_a = compute_commitment_hash(
        agent_id="agent_sig_test",
        public_key_id="pk-ed25519-1",
        round_id="round_001",
        context_window_id="ctxw_001",
        commit_payload_hash="sha256:abcdef0123456789",
        commit_deadline=now + timedelta(minutes=1),
        reveal_deadline=now + timedelta(minutes=2),
    )
    digest_b = compute_commitment_hash(
        context_window_id="ctxw_001",
        round_id="round_001",
        public_key_id="pk-ed25519-1",
        agent_id="agent_sig_test",
        commit_payload_hash="sha256:abcdef0123456789",
        commit_deadline=now + timedelta(minutes=1),
        reveal_deadline=now + timedelta(minutes=2),
    )
    assert digest_a == digest_b


def test_commitment_hash_changes_when_deadline_changes() -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    digest_a = compute_commitment_hash(
        agent_id="agent_sig_test",
        public_key_id="pk-ed25519-1",
        round_id="round_001",
        context_window_id="ctxw_001",
        commit_payload_hash="sha256:abcdef0123456789",
        commit_deadline=now + timedelta(minutes=1),
        reveal_deadline=now + timedelta(minutes=2),
    )
    digest_b = compute_commitment_hash(
        agent_id="agent_sig_test",
        public_key_id="pk-ed25519-1",
        round_id="round_001",
        context_window_id="ctxw_001",
        commit_payload_hash="sha256:abcdef0123456789",
        commit_deadline=now + timedelta(minutes=3),
        reveal_deadline=now + timedelta(minutes=4),
    )
    assert digest_a != digest_b


def test_verify_commitment_record_accepts_legacy_hash() -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    legacy_hash = compute_commitment_hash_legacy_v1(
        agent_id="agent_sig_test",
        public_key_id="pk-ed25519-1",
        round_id="round_001",
        context_window_id="ctxw_001",
        commit_payload_hash="sha256:abcdef0123456789",
    )
    from agent_arena.contracts.commit_reveal import CommitRevealStatusV1, DecisionCommitmentV1

    commitment = DecisionCommitmentV1(
        commitment_id="cr_commit_legacy_test_001",
        agent_id="agent_sig_test",
        public_key_id="pk-ed25519-1",
        round_id="round_001",
        context_window_id="ctxw_001",
        commitment_hash=legacy_hash,
        commit_payload_hash="sha256:abcdef0123456789",
        committed_at=now,
        commit_deadline=now + timedelta(minutes=1),
        reveal_deadline=now + timedelta(minutes=2),
        status=CommitRevealStatusV1.COMMITTED,
    )
    assert verify_commitment_record(commitment=commitment) is True
