from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.commit_reveal import (
    CommitmentVerificationStatusV1,
    CommitRevealVerificationResultV1,
    DecisionCommitmentV1,
    DecisionRevealV1,
)
from agent_arena.contracts.commit_reveal_audit import (
    CommitRevealAuditArtifactV1,
    CommitRevealAuditVerificationStatusV1,
)
from agent_arena.sdk.signing import decision_payload_hash
from agent_arena.storage.base import StorageInterfaceV1
from agent_arena.storage.local_jsonl import LocalFileStorage


def _canonical_sha256(payload: dict[str, Any]) -> str:
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return f"sha256:{hashlib.sha256(text.encode('utf-8')).hexdigest()}"


def compute_commit_reveal_audit_artifact_hash(artifact: CommitRevealAuditArtifactV1) -> str:
    canonical = artifact.model_dump(mode="json")
    canonical.pop("generated_at", None)
    canonical.pop("artifact_hash", None)
    return _canonical_sha256(canonical)


def build_commit_reveal_audit_artifact(
    *,
    commitment: DecisionCommitmentV1,
    reveal: DecisionRevealV1,
    verification_result: CommitRevealVerificationResultV1,
    verifier_version: str = "v1",
    generated_at: datetime | None = None,
) -> CommitRevealAuditArtifactV1:
    artifact = CommitRevealAuditArtifactV1(
        generated_at=(generated_at or datetime.now(UTC).replace(microsecond=0)),
        round_id=commitment.round_id,
        context_window_id=commitment.context_window_id,
        commitment_id=commitment.commitment_id,
        agent_id=commitment.agent_id,
        public_key_id=commitment.public_key_id,
        commitment_hash=commitment.commitment_hash,
        reveal_payload_hash=verification_result.reveal_payload_hash,
        signed_decision_payload_hash=decision_payload_hash(reveal.decision_payload),
        verification_status=(
            CommitRevealAuditVerificationStatusV1.PASS
            if verification_result.status == CommitmentVerificationStatusV1.PASS
            else CommitRevealAuditVerificationStatusV1.FAIL
        ),
        failure_reason=verification_result.failure_reason,
        verifier_version=verifier_version,
        artifact_hash="sha256:" + ("0" * 64),
    )
    return artifact.model_copy(update={"artifact_hash": compute_commit_reveal_audit_artifact_hash(artifact)})


def write_commit_reveal_audit_artifact(
    *,
    artifact: CommitRevealAuditArtifactV1,
    output_dir: Path,
    storage: StorageInterfaceV1 | None = None,
) -> Path:
    local = storage or LocalFileStorage(output_dir)
    local.ensure_dir(".")
    output_path = output_dir / f"{artifact.commitment_id}.audit.v1.json"
    local.atomic_write_json(output_path.name, artifact.model_dump(mode="json"))
    return output_path
