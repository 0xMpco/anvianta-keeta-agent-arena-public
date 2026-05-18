from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from agent_arena.contracts.commit_reveal import (
    CommitmentVerificationStatusV1,
    CommitRevealStatusV1,
    CommitRevealVerificationResultV1,
    DecisionCommitmentV1,
    DecisionRevealV1,
    RevealVerificationStatusV1,
)
from agent_arena.identity.intake_verifier import verify_decision_intake_trust_boundary
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.security.agent_id import validate_agent_id
from agent_arena.storage.base import StorageInterfaceV1
from agent_arena.storage.local_jsonl import LocalFileStorage


class CommitRevealError(ValueError):
    pass


class CommitRevealStorageV1:
    def __init__(self, base_dir: Path, storage: StorageInterfaceV1 | None = None) -> None:
        self.base_dir = base_dir
        self.storage: StorageInterfaceV1 = storage or LocalFileStorage(base_dir)
        self.commitments_key = "commitments_v1.jsonl"
        self.reveals_key = "reveals_v1.jsonl"
        self.commitments_path = base_dir / self.commitments_key
        self.reveals_path = base_dir / self.reveals_key

    def append_commitment(self, commitment: DecisionCommitmentV1) -> None:
        self.storage.append_jsonl(self.commitments_key, commitment.model_dump(mode="json"))

    def append_reveal(self, reveal: DecisionRevealV1) -> None:
        self.storage.append_jsonl(self.reveals_key, reveal.model_dump(mode="json"))

    def read_commitment(self, commitment_id: str) -> DecisionCommitmentV1 | None:
        rows = self.storage.read_jsonl(self.commitments_key)
        for row in rows:
            if row.get("commitment_id") == commitment_id:
                return DecisionCommitmentV1.model_validate(row)
        return None

    def read_reveals_for_commitment(self, commitment_id: str) -> list[DecisionRevealV1]:
        rows = self.storage.read_jsonl(self.reveals_key)
        reveals: list[DecisionRevealV1] = []
        for row in rows:
            if row.get("commitment_id") == commitment_id:
                reveals.append(DecisionRevealV1.model_validate(row))
        return reveals


def _utc_now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def _canonical_sha256(payload: dict[str, Any]) -> str:
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return f"sha256:{hashlib.sha256(text.encode('utf-8')).hexdigest()}"


def _strip_nondeterministic_decision_fields(decision_payload: dict[str, Any]) -> dict[str, Any]:
    excluded = {"generated_at", "status", "signature"}
    return {str(k): v for k, v in decision_payload.items() if k not in excluded}


def _nonce_hash(nonce: str) -> str:
    return f"sha256:{hashlib.sha256(nonce.encode('utf-8')).hexdigest()}"


def compute_reveal_payload_hash(*, decision_payload: dict[str, Any]) -> str:
    return _canonical_sha256(_strip_nondeterministic_decision_fields(decision_payload))


def compute_commit_payload_hash(
    *,
    decision_payload: dict[str, Any],
    nonce: str,
) -> str:
    normalized_payload = _strip_nondeterministic_decision_fields(decision_payload)
    payload_hash = _canonical_sha256(normalized_payload)
    return _canonical_sha256({"decision_payload_hash": payload_hash, "nonce_hash": _nonce_hash(nonce)})


def compute_commitment_hash(
    *,
    agent_id: str,
    public_key_id: str,
    round_id: str,
    context_window_id: str,
    commit_payload_hash: str,
    policy_version: str | None = None,
    salt_commitment: str | None = None,
    commit_deadline: datetime | None = None,
    reveal_deadline: datetime | None = None,
) -> str:
    """Deterministic commitment hash for commit-reveal v1.

    Canonical material includes only deterministic intent-binding fields:
    - `agent_id`, `public_key_id`, `round_id`, `context_window_id`
    - `commit_payload_hash` (hash of decision payload hash + nonce hash)
    - optional `policy_version`, optional `salt_commitment`

    Excluded by design:
    - generated timestamps (`generated_at`, `committed_at`)
    - mutable state (`status`)
    - signature envelope (`signature`)
    - any nondeterministic metadata
    """
    material: dict[str, Any] = {
        "agent_id": validate_agent_id(agent_id, field_name="agent_id"),
        "public_key_id": public_key_id,
        "round_id": round_id,
        "context_window_id": context_window_id,
        "commit_payload_hash": commit_payload_hash,
    }
    if commit_deadline is not None:
        material["commit_deadline"] = commit_deadline.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    if reveal_deadline is not None:
        material["reveal_deadline"] = reveal_deadline.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    if policy_version:
        material["policy_version"] = policy_version
    if salt_commitment:
        material["salt_commitment"] = salt_commitment
    return _canonical_sha256(material)


def compute_commitment_hash_legacy_v1(
    *,
    agent_id: str,
    public_key_id: str,
    round_id: str,
    context_window_id: str,
    commit_payload_hash: str,
    policy_version: str | None = None,
    salt_commitment: str | None = None,
) -> str:
    return compute_commitment_hash(
        agent_id=agent_id,
        public_key_id=public_key_id,
        round_id=round_id,
        context_window_id=context_window_id,
        commit_payload_hash=commit_payload_hash,
        policy_version=policy_version,
        salt_commitment=salt_commitment,
        commit_deadline=None,
        reveal_deadline=None,
    )


def build_commitment(
    *,
    storage: CommitRevealStorageV1,
    agent_id: str,
    public_key_id: str,
    round_id: str,
    context_window_id: str,
    decision_payload: dict[str, Any],
    nonce: str,
    commit_deadline: datetime,
    reveal_deadline: datetime,
    commitment_id: str | None = None,
    policy_version: str | None = None,
    salt_commitment: str | None = None,
    now: datetime | None = None,
) -> DecisionCommitmentV1:
    current = _utc_now() if now is None else now
    if current > commit_deadline:
        raise CommitRevealError("late commit rejected: commit_deadline exceeded")

    commit_payload_hash = compute_commit_payload_hash(decision_payload=decision_payload, nonce=nonce)
    commitment_hash = compute_commitment_hash(
        agent_id=agent_id,
        public_key_id=public_key_id,
        round_id=round_id,
        context_window_id=context_window_id,
        commit_payload_hash=commit_payload_hash,
        policy_version=policy_version,
        salt_commitment=salt_commitment,
        commit_deadline=commit_deadline,
        reveal_deadline=reveal_deadline,
    )
    commitment = DecisionCommitmentV1(
        commitment_id=commitment_id or f"cr_commit_{uuid4().hex}",
        agent_id=agent_id,
        public_key_id=public_key_id,
        round_id=round_id,
        context_window_id=context_window_id,
        commitment_hash=commitment_hash,
        commit_payload_hash=commit_payload_hash,
        committed_at=current,
        commit_deadline=commit_deadline,
        reveal_deadline=reveal_deadline,
        status=CommitRevealStatusV1.COMMITTED,
    )
    storage.append_commitment(commitment)
    return commitment


def verify_commitment_record(
    *,
    commitment: DecisionCommitmentV1,
) -> bool:
    expected = compute_commitment_hash(
        agent_id=commitment.agent_id,
        public_key_id=commitment.public_key_id,
        round_id=commitment.round_id,
        context_window_id=commitment.context_window_id,
        commit_payload_hash=commitment.commit_payload_hash,
        commit_deadline=commitment.commit_deadline,
        reveal_deadline=commitment.reveal_deadline,
    )
    if expected == commitment.commitment_hash:
        return True
    legacy = compute_commitment_hash_legacy_v1(
        agent_id=commitment.agent_id,
        public_key_id=commitment.public_key_id,
        round_id=commitment.round_id,
        context_window_id=commitment.context_window_id,
        commit_payload_hash=commitment.commit_payload_hash,
    )
    return legacy == commitment.commitment_hash


def build_reveal(
    *,
    commitment_id: str,
    agent_id: str,
    round_id: str,
    context_window_id: str,
    decision_payload: dict[str, Any],
    nonce: str,
    verification_status: RevealVerificationStatusV1 = RevealVerificationStatusV1.PASS,
    now: datetime | None = None,
) -> DecisionRevealV1:
    return DecisionRevealV1(
        commitment_id=commitment_id,
        agent_id=agent_id,
        round_id=round_id,
        context_window_id=context_window_id,
        decision_payload=decision_payload,
        nonce=nonce,
        revealed_at=_utc_now() if now is None else now,
        verification_status=verification_status,
    )


def verify_reveal_against_commitment(
    *,
    storage: CommitRevealStorageV1,
    reveal: DecisionRevealV1,
    registry: PublicKeyRegistry,
    allow_legacy_unsigned_demo_only: bool,
    external_mode: bool,
    now: datetime | None = None,
) -> CommitRevealVerificationResultV1:
    current = _utc_now() if now is None else now
    commitment = storage.read_commitment(reveal.commitment_id)
    if commitment is None:
        raise CommitRevealError(f"unknown commitment_id: {reveal.commitment_id}")

    if current > commitment.reveal_deadline:
        raise CommitRevealError("late reveal rejected: reveal_deadline exceeded")

    existing_reveals = storage.read_reveals_for_commitment(reveal.commitment_id)
    if existing_reveals:
        raise CommitRevealError("duplicate reveal rejected for commitment")

    if reveal.agent_id != commitment.agent_id:
        raise CommitRevealError("reveal agent_id mismatch")
    if reveal.round_id != commitment.round_id:
        raise CommitRevealError("reveal round_id mismatch")
    if reveal.context_window_id != commitment.context_window_id:
        raise CommitRevealError("reveal context_window_id mismatch")

    recomputed_commit_payload_hash = compute_commit_payload_hash(decision_payload=reveal.decision_payload, nonce=reveal.nonce)
    reveal_payload_hash = compute_reveal_payload_hash(decision_payload=reveal.decision_payload)

    if recomputed_commit_payload_hash != commitment.commit_payload_hash:
        result = CommitRevealVerificationResultV1(
            commitment_id=commitment.commitment_id,
            agent_id=commitment.agent_id,
            round_id=commitment.round_id,
            context_window_id=commitment.context_window_id,
            commitment_hash=commitment.commitment_hash,
            reveal_payload_hash=reveal_payload_hash,
            status=CommitmentVerificationStatusV1.FAIL,
            failure_reason="commit payload hash mismatch",
            verified_at=current,
        )
        storage.append_reveal(reveal.model_copy(update={"verification_status": RevealVerificationStatusV1.FAIL}))
        return result

    verify_decision_intake_trust_boundary(
        decision_payload=reveal.decision_payload,
        registry=registry,
        allow_legacy_unsigned_demo_only=allow_legacy_unsigned_demo_only,
        external_mode=external_mode,
    )

    storage.append_reveal(reveal.model_copy(update={"verification_status": RevealVerificationStatusV1.PASS}))
    return CommitRevealVerificationResultV1(
        commitment_id=commitment.commitment_id,
        agent_id=commitment.agent_id,
        round_id=commitment.round_id,
        context_window_id=commitment.context_window_id,
        commitment_hash=commitment.commitment_hash,
        reveal_payload_hash=reveal_payload_hash,
        status=CommitmentVerificationStatusV1.PASS,
        failure_reason=None,
        verified_at=current,
    )
