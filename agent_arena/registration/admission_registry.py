from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from agent_arena.contracts.admission_audit import AdmissionAuditEventTypeV1, AdmissionAuditEventV1
from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1, AgentAdmissionStatus, AgentAdmissionTier
from agent_arena.security.agent_id import validate_agent_id
from agent_arena.storage.base import StorageInterfaceV1
from agent_arena.storage.local_jsonl import LocalFileStorage

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ADMISSION_REGISTRY_PATH = ROOT / "runtime" / "admission" / "admission_registry_v1.json"
DEFAULT_ADMISSION_AUDIT_LOG_PATH = ROOT / "runtime" / "admission" / "admission_audit_v1.jsonl"


class AdmissionRegistryV1:
    def __init__(
        self,
        registry_path: Path = DEFAULT_ADMISSION_REGISTRY_PATH,
        *,
        audit_log_path: Path = DEFAULT_ADMISSION_AUDIT_LOG_PATH,
        storage: StorageInterfaceV1 | None = None,
    ) -> None:
        self.registry_path = registry_path
        self.audit_log_path = audit_log_path
        self.base_dir = registry_path.parent.resolve()
        self.storage: StorageInterfaceV1 = storage or LocalFileStorage(self.base_dir)
        self.registry_key = self._to_storage_key(self.registry_path)
        self.audit_log_key = self._to_storage_key(self.audit_log_path)

    def _to_storage_key(self, path: Path) -> str:
        if path.is_absolute():
            resolved = path.resolve()
            try:
                return str(resolved.relative_to(self.base_dir))
            except ValueError as exc:
                raise ValueError(f"path must be within admission registry base_dir: {path}") from exc
        return str(path)

    @staticmethod
    def _canonical_hash(payload: dict[str, object]) -> str:
        text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return f"sha256:{hashlib.sha256(text.encode('utf-8')).hexdigest()}"

    def _load_registry(self) -> dict[str, object]:
        payload = self.storage.read_json(self.registry_key)
        if not payload:
            return {
                "schema_version": "agent_arena.admission_registry.v1",
                "updated_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
                "profiles": {},
            }
        profiles = payload.get("profiles")
        if not isinstance(profiles, dict):
            payload["profiles"] = {}
        return payload

    def _save_registry(self, profiles: dict[str, AgentAdmissionProfileV1]) -> None:
        body = {
            "schema_version": "agent_arena.admission_registry.v1",
            "updated_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "profiles": {agent_id: profile.model_dump(mode="json") for agent_id, profile in sorted(profiles.items())},
        }
        self.storage.atomic_write_json(self.registry_key, body)

    def _load_profiles(self) -> dict[str, AgentAdmissionProfileV1]:
        payload = self._load_registry()
        raw = payload.get("profiles", {})
        out: dict[str, AgentAdmissionProfileV1] = {}
        if isinstance(raw, dict):
            for agent_id, profile_payload in raw.items():
                if isinstance(profile_payload, dict):
                    out[agent_id] = AgentAdmissionProfileV1.model_validate(profile_payload)
        return out

    def _read_audit_events(self) -> list[AdmissionAuditEventV1]:
        rows = self.storage.read_jsonl(self.audit_log_key)
        return [AdmissionAuditEventV1.model_validate(row) for row in rows]

    def _append_audit_event(
        self,
        *,
        event_type: AdmissionAuditEventTypeV1,
        agent_id: str,
        previous_tier: AgentAdmissionTier | None,
        new_tier: AgentAdmissionTier | None,
        previous_status: AgentAdmissionStatus | None,
        new_status: AgentAdmissionStatus | None,
        reason: str | None,
    ) -> AdmissionAuditEventV1:
        events = self._read_audit_events()
        prev_hash = events[-1].event_hash if events else None
        occurred = datetime.now(UTC).replace(microsecond=0)
        event = AdmissionAuditEventV1(
            event_id=f"admevt_{uuid4().hex[:16]}",
            event_type=event_type,
            agent_id=agent_id,
            previous_tier=previous_tier,
            new_tier=new_tier,
            previous_status=previous_status,
            new_status=new_status,
            reason=reason,
            occurred_at=occurred,
            previous_event_hash=prev_hash,
            event_hash="sha256:" + "0" * 64,
        )
        event_hash = self._canonical_hash(event.model_dump(mode="json", exclude={"event_hash"}))
        final_event = event.model_copy(update={"event_hash": event_hash})
        self.storage.append_jsonl(self.audit_log_key, final_event.model_dump(mode="json"))
        return final_event

    def register_admission_profile(self, profile: AgentAdmissionProfileV1, *, reason: str | None = None) -> AgentAdmissionProfileV1:
        agent_id = validate_agent_id(profile.agent_id, field_name="admission.agent_id")
        profiles = self._load_profiles()
        if agent_id in profiles:
            raise ValueError(f"admission profile already exists: {agent_id}")
        profiles[agent_id] = profile
        self._save_registry(profiles)
        self._append_audit_event(
            event_type="admission_profile_created",
            agent_id=agent_id,
            previous_tier=None,
            new_tier=profile.tier,
            previous_status=None,
            new_status=profile.status,
            reason=reason,
        )
        return profile

    def get_admission_profile(self, agent_id: str) -> AgentAdmissionProfileV1 | None:
        safe_agent_id = validate_agent_id(agent_id, field_name="admission.agent_id")
        profiles = self._load_profiles()
        return profiles.get(safe_agent_id)

    def upsert_admission_profile(self, profile: AgentAdmissionProfileV1, *, reason: str | None = None) -> AgentAdmissionProfileV1:
        existing = self.get_admission_profile(profile.agent_id)
        if existing is None:
            return self.register_admission_profile(profile, reason=reason)
        result = existing
        if existing.tier != profile.tier:
            result = self.update_admission_tier(profile.agent_id, profile.tier, reason=reason)
        if result.status != profile.status:
            result = self.update_admission_status(profile.agent_id, profile.status, reason=reason)
        if result.signed_identity_required != profile.signed_identity_required or result.reward_eligible != profile.reward_eligible:
            profiles = self._load_profiles()
            updated = result.model_copy(
                update={
                    "signed_identity_required": profile.signed_identity_required,
                    "reward_eligible": profile.reward_eligible,
                }
            )
            profiles[profile.agent_id] = updated
            self._save_registry(profiles)
            result = updated
        return result

    def update_admission_status(
        self,
        agent_id: str,
        new_status: AgentAdmissionStatus,
        *,
        reason: str | None = None,
        event_type: AdmissionAuditEventTypeV1 = "status_changed",
    ) -> AgentAdmissionProfileV1:
        safe_agent_id = validate_agent_id(agent_id, field_name="admission.agent_id")
        profiles = self._load_profiles()
        current = profiles.get(safe_agent_id)
        if current is None:
            raise ValueError(f"unknown agent_id: {safe_agent_id}")
        if current.status == new_status:
            return current
        updated = current.model_copy(update={"status": new_status})
        profiles[safe_agent_id] = updated
        self._save_registry(profiles)
        self._append_audit_event(
            event_type=event_type,
            agent_id=safe_agent_id,
            previous_tier=current.tier,
            new_tier=updated.tier,
            previous_status=current.status,
            new_status=updated.status,
            reason=reason,
        )
        return updated

    def update_admission_tier(self, agent_id: str, new_tier: AgentAdmissionTier, *, reason: str | None = None) -> AgentAdmissionProfileV1:
        safe_agent_id = validate_agent_id(agent_id, field_name="admission.agent_id")
        profiles = self._load_profiles()
        current = profiles.get(safe_agent_id)
        if current is None:
            raise ValueError(f"unknown agent_id: {safe_agent_id}")
        if current.tier == new_tier:
            return current
        updated = current.model_copy(update={"tier": new_tier})
        profiles[safe_agent_id] = updated
        self._save_registry(profiles)
        self._append_audit_event(
            event_type="tier_changed",
            agent_id=safe_agent_id,
            previous_tier=current.tier,
            new_tier=updated.tier,
            previous_status=current.status,
            new_status=updated.status,
            reason=reason,
        )
        return updated

    def suspend_agent(self, agent_id: str, *, reason: str | None = None) -> AgentAdmissionProfileV1:
        return self.update_admission_status(agent_id, AgentAdmissionStatus.SUSPENDED, reason=reason, event_type="agent_suspended")

    def reinstate_agent(self, agent_id: str, *, reason: str | None = None) -> AgentAdmissionProfileV1:
        return self.update_admission_status(agent_id, AgentAdmissionStatus.APPROVED, reason=reason, event_type="agent_reinstated")

    def mark_under_review(self, agent_id: str, *, reason: str | None = None) -> AgentAdmissionProfileV1:
        return self.update_admission_status(agent_id, AgentAdmissionStatus.PENDING, reason=reason, event_type="agent_under_review")

    def disqualify_agent(self, agent_id: str, *, reason: str | None = None) -> AgentAdmissionProfileV1:
        return self.update_admission_status(agent_id, AgentAdmissionStatus.REJECTED, reason=reason, event_type="agent_disqualified")

    def suspend_agent_governed(
        self,
        agent_id: str,
        *,
        operator_id: str,
        operator_role: str,
        reason: str,
        evidence_refs: list[str] | None = None,
        governance_store: object | None = None,
    ) -> AgentAdmissionProfileV1:
        updated = self.suspend_agent(agent_id, reason=reason)
        if governance_store is not None:
            from agent_arena.contracts.admission_governance import AdmissionOperatorRole
            from agent_arena.registration.admission_governance import AdmissionGovernanceStoreV1

            if not isinstance(governance_store, AdmissionGovernanceStoreV1):
                raise ValueError("governance_store must be AdmissionGovernanceStoreV1")
            action = governance_store.create_governance_action(
                agent_id=agent_id,
                action_type="SUSPEND_AGENT",
                operator_id=operator_id,
                operator_role=AdmissionOperatorRole(operator_role),
                reason=reason,
                evidence_refs=evidence_refs,
            )
            governance_store.append_governance_action(action)
        return updated

    def disqualify_agent_governed(
        self,
        agent_id: str,
        *,
        operator_id: str,
        operator_role: str,
        reason: str,
        evidence_refs: list[str] | None = None,
        governance_store: object | None = None,
    ) -> AgentAdmissionProfileV1:
        updated = self.disqualify_agent(agent_id, reason=reason)
        if governance_store is not None:
            from agent_arena.contracts.admission_governance import AdmissionOperatorRole
            from agent_arena.registration.admission_governance import AdmissionGovernanceStoreV1

            if not isinstance(governance_store, AdmissionGovernanceStoreV1):
                raise ValueError("governance_store must be AdmissionGovernanceStoreV1")
            action = governance_store.create_governance_action(
                agent_id=agent_id,
                action_type="DISQUALIFY_AGENT",
                operator_id=operator_id,
                operator_role=AdmissionOperatorRole(operator_role),
                reason=reason,
                evidence_refs=evidence_refs,
            )
            governance_store.append_governance_action(action)
        return updated

    def read_audit_events(self) -> list[AdmissionAuditEventV1]:
        return self._read_audit_events()


__all__ = [
    "AdmissionRegistryV1",
    "DEFAULT_ADMISSION_REGISTRY_PATH",
    "DEFAULT_ADMISSION_AUDIT_LOG_PATH",
]
