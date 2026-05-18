from __future__ import annotations

import base64
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from agent_arena.contracts.admission_governance import (
    AdmissionDisputeStatusV1,
    AdmissionDisputeV1,
    AdmissionGovernanceActionTypeV1,
    AdmissionGovernanceActionV1,
    AdmissionOperatorRole,
)
from agent_arena.contracts.agent_admission import AgentAdmissionStatus, AgentAdmissionTier
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.registration.admission_registry import AdmissionRegistryV1
from agent_arena.security.agent_id import validate_agent_id
from agent_arena.storage.base import StorageInterfaceV1
from agent_arena.storage.local_jsonl import LocalFileStorage

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_GOVERNANCE_ACTIONS_PATH = ROOT / "runtime" / "admission" / "governance_actions.jsonl"
DEFAULT_DISPUTES_PATH = ROOT / "runtime" / "admission" / "disputes.jsonl"


class AdmissionGovernanceStoreV1:
    def __init__(
        self,
        *,
        actions_path: Path = DEFAULT_GOVERNANCE_ACTIONS_PATH,
        disputes_path: Path = DEFAULT_DISPUTES_PATH,
        storage: StorageInterfaceV1 | None = None,
    ) -> None:
        self.actions_path = actions_path
        self.disputes_path = disputes_path
        self.base_dir = actions_path.parent.resolve()
        self.storage: StorageInterfaceV1 = storage or LocalFileStorage(self.base_dir)
        self.actions_key = self._to_storage_key(actions_path)
        self.disputes_key = self._to_storage_key(disputes_path)

    def _to_storage_key(self, path: Path) -> str:
        if path.is_absolute():
            resolved = path.resolve()
            try:
                return str(resolved.relative_to(self.base_dir))
            except ValueError as exc:
                raise ValueError(f"path must be within governance base_dir: {path}") from exc
        return str(path)

    def _read_actions(self) -> list[AdmissionGovernanceActionV1]:
        return [AdmissionGovernanceActionV1.model_validate(row) for row in self.storage.read_jsonl(self.actions_key)]

    def _read_disputes(self) -> list[AdmissionDisputeV1]:
        return [AdmissionDisputeV1.model_validate(row) for row in self.storage.read_jsonl(self.disputes_key)]

    @staticmethod
    def _compute_action_hash(action: AdmissionGovernanceActionV1) -> str:
        payload = action.model_dump(mode="json")
        payload.pop("action_hash", None)
        return canonical_json_hash(payload)

    def create_governance_action(
        self,
        *,
        agent_id: str,
        action_type: AdmissionGovernanceActionTypeV1,
        operator_id: str,
        operator_role: AdmissionOperatorRole,
        reason: str,
        evidence_refs: list[str] | None = None,
        signature: str | None = None,
        public_key_id: str | None = None,
        signing_algorithm: str | None = None,
        created_at: datetime | None = None,
    ) -> AdmissionGovernanceActionV1:
        safe_agent_id = validate_agent_id(agent_id, field_name="admission_governance.agent_id")
        evidence = sorted(set(evidence_refs or []))
        existing = self._read_actions()
        prev_hash = existing[-1].action_hash if existing else None

        action = AdmissionGovernanceActionV1(
            action_id=f"govact_{uuid4().hex[:16]}",
            agent_id=safe_agent_id,
            action_type=action_type,
            operator_id=operator_id.strip(),
            operator_role=operator_role,
            reason=reason.strip(),
            evidence_refs=evidence,
            created_at=(created_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0),
            action_hash="sha256:" + "0" * 64,
            previous_action_hash=prev_hash,
            signature=signature,
            public_key_id=public_key_id,
            signing_algorithm=signing_algorithm,
        )
        return action.model_copy(update={"action_hash": self._compute_action_hash(action)})

    def append_governance_action(self, action: AdmissionGovernanceActionV1) -> AdmissionGovernanceActionV1:
        expected_hash = self._compute_action_hash(action)
        if action.action_hash != expected_hash:
            raise ValueError("governance action_hash mismatch")

        existing = self._read_actions()
        expected_prev = existing[-1].action_hash if existing else None
        if action.previous_action_hash != expected_prev:
            raise ValueError("governance previous_action_hash mismatch")

        self.storage.append_jsonl(self.actions_key, action.model_dump(mode="json"))
        return action

    def read_governance_actions(self, agent_id: str | None = None) -> list[AdmissionGovernanceActionV1]:
        actions = self._read_actions()
        if agent_id is None:
            return actions
        safe_agent_id = validate_agent_id(agent_id, field_name="admission_governance.agent_id")
        return [row for row in actions if row.agent_id == safe_agent_id]

    def open_dispute(
        self,
        *,
        agent_id: str,
        disputed_action_id: str,
        submitted_by: str,
        reason: str,
        created_at: datetime | None = None,
    ) -> AdmissionDisputeV1:
        safe_agent_id = validate_agent_id(agent_id, field_name="admission_dispute.agent_id")
        dispute = AdmissionDisputeV1(
            dispute_id=f"disp_{uuid4().hex[:16]}",
            agent_id=safe_agent_id,
            disputed_action_id=disputed_action_id,
            submitted_by=submitted_by.strip(),
            reason=reason.strip(),
            status="OPEN",
            created_at=(created_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0),
        )
        self.storage.append_jsonl(self.disputes_key, dispute.model_dump(mode="json"))
        return dispute

    def resolve_dispute(
        self,
        *,
        dispute_id: str,
        resolution: str,
        status: AdmissionDisputeStatusV1 = "RESOLVED",
        resolved_at: datetime | None = None,
    ) -> AdmissionDisputeV1:
        if status not in {"UNDER_REVIEW", "RESOLVED"}:
            raise ValueError("status must be UNDER_REVIEW or RESOLVED")

        rows = self._read_disputes()
        idx = next((i for i, row in enumerate(rows) if row.dispute_id == dispute_id), None)
        if idx is None:
            raise ValueError(f"unknown dispute_id: {dispute_id}")

        updated = rows[idx].model_copy(
            update={
                "status": status,
                "resolution": resolution.strip(),
                "resolved_at": (resolved_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0),
            }
        )
        rows[idx] = updated
        self._rewrite_disputes_jsonl(rows)
        return updated

    def _rewrite_disputes_jsonl(self, rows: list[AdmissionDisputeV1]) -> None:
        path = Path(self.disputes_key)
        base = self.base_dir
        target = base / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            "".join(json.dumps(row.model_dump(mode="json"), ensure_ascii=True, sort_keys=True) + "\n" for row in rows),
            encoding="utf-8",
        )

    def read_disputes(self, agent_id: str | None = None) -> list[AdmissionDisputeV1]:
        rows = self._read_disputes()
        if agent_id is None:
            return rows
        safe_agent_id = validate_agent_id(agent_id, field_name="admission_dispute.agent_id")
        return [row for row in rows if row.agent_id == safe_agent_id]


def sign_governance_action(
    *,
    action: AdmissionGovernanceActionV1,
    private_key_b64: str,
    public_key_id: str,
) -> AdmissionGovernanceActionV1:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    private_key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_key_b64.encode("ascii"), validate=True))
    payload = action.model_dump(mode="json")
    payload.pop("action_hash", None)
    payload.pop("signature", None)
    payload.pop("public_key_id", None)
    payload.pop("signing_algorithm", None)
    signature = private_key.sign(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))
    updated = action.model_copy(
        update={
            "signature": base64.b64encode(signature).decode("ascii"),
            "public_key_id": public_key_id,
            "signing_algorithm": "ED25519",
        }
    )
    return updated.model_copy(update={"action_hash": AdmissionGovernanceStoreV1._compute_action_hash(updated)})


def verify_governance_action_signature(*, action: AdmissionGovernanceActionV1, public_key_b64: str) -> bool:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    if action.signing_algorithm != "ED25519" or not action.signature:
        return False
    public_key = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64.encode("ascii"), validate=True))
    payload = action.model_dump(mode="json")
    payload.pop("action_hash", None)
    payload.pop("signature", None)
    payload.pop("public_key_id", None)
    payload.pop("signing_algorithm", None)
    signature = base64.b64decode(action.signature.encode("ascii"), validate=True)
    public_key.verify(signature, json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))
    return True


def governed_suspend_agent(
    *,
    registry: AdmissionRegistryV1,
    governance: AdmissionGovernanceStoreV1,
    agent_id: str,
    operator_id: str,
    operator_role: AdmissionOperatorRole,
    reason: str,
    evidence_refs: list[str] | None = None,
) -> AgentAdmissionStatus:
    profile = registry.suspend_agent(agent_id, reason=reason)
    action = governance.create_governance_action(
        agent_id=agent_id,
        action_type="SUSPEND_AGENT",
        operator_id=operator_id,
        operator_role=operator_role,
        reason=reason,
        evidence_refs=evidence_refs,
    )
    governance.append_governance_action(action)
    return profile.status


def governed_disqualify_agent(
    *,
    registry: AdmissionRegistryV1,
    governance: AdmissionGovernanceStoreV1,
    agent_id: str,
    operator_id: str,
    operator_role: AdmissionOperatorRole,
    reason: str,
    evidence_refs: list[str] | None = None,
) -> AgentAdmissionStatus:
    profile = registry.disqualify_agent(agent_id, reason=reason)
    action = governance.create_governance_action(
        agent_id=agent_id,
        action_type="DISQUALIFY_AGENT",
        operator_id=operator_id,
        operator_role=operator_role,
        reason=reason,
        evidence_refs=evidence_refs,
    )
    governance.append_governance_action(action)
    return profile.status


def governed_mark_under_review(
    *,
    registry: AdmissionRegistryV1,
    governance: AdmissionGovernanceStoreV1,
    agent_id: str,
    operator_id: str,
    operator_role: AdmissionOperatorRole,
    reason: str,
    evidence_refs: list[str] | None = None,
) -> AgentAdmissionStatus:
    profile = registry.mark_under_review(agent_id, reason=reason)
    action = governance.create_governance_action(
        agent_id=agent_id,
        action_type="MARK_UNDER_REVIEW",
        operator_id=operator_id,
        operator_role=operator_role,
        reason=reason,
        evidence_refs=evidence_refs,
    )
    governance.append_governance_action(action)
    return profile.status


def governed_update_tier(
    *,
    registry: AdmissionRegistryV1,
    governance: AdmissionGovernanceStoreV1,
    agent_id: str,
    new_tier: AgentAdmissionTier,
    operator_id: str,
    operator_role: AdmissionOperatorRole,
    reason: str,
    evidence_refs: list[str] | None = None,
):
    profile = registry.update_admission_tier(agent_id, new_tier, reason=reason)
    action = governance.create_governance_action(
        agent_id=agent_id,
        action_type="UPDATE_TIER",
        operator_id=operator_id,
        operator_role=operator_role,
        reason=reason,
        evidence_refs=evidence_refs,
    )
    governance.append_governance_action(action)
    return profile


__all__ = [
    "AdmissionGovernanceStoreV1",
    "DEFAULT_GOVERNANCE_ACTIONS_PATH",
    "DEFAULT_DISPUTES_PATH",
    "governed_suspend_agent",
    "governed_disqualify_agent",
    "governed_mark_under_review",
    "governed_update_tier",
    "sign_governance_action",
    "verify_governance_action_signature",
]
