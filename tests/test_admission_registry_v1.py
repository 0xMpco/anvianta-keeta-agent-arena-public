from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1, AgentAdmissionStatus, AgentAdmissionTier
from agent_arena.kernel.admission_policy import (
    can_appear_publicly,
    can_join_verified_leaderboard,
    can_receive_rewards,
    requires_manual_review,
)
from agent_arena.registration.admission_registry import AdmissionRegistryV1
from agent_arena.storage.exceptions import StoragePathTraversalError
from agent_arena.storage.local_jsonl import LocalFileStorage


def _profile(agent_id: str = "agent_registry_1") -> AgentAdmissionProfileV1:
    return AgentAdmissionProfileV1(
        agent_id=agent_id,
        tier=AgentAdmissionTier.TIER_2_VERIFIED_BUILDER,
        status=AgentAdmissionStatus.APPROVED,
        signed_identity_required=True,
        reward_eligible=False,
    )


def _canonical_hash(payload: dict[str, object]) -> str:
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return f"sha256:{hashlib.sha256(text.encode('utf-8')).hexdigest()}"


def test_profile_creation_and_lookup(tmp_path: Path) -> None:
    registry = AdmissionRegistryV1(
        registry_path=tmp_path / "admission_registry_v1.json",
        audit_log_path=tmp_path / "admission_audit_v1.jsonl",
        storage=LocalFileStorage(tmp_path),
    )
    created = registry.register_admission_profile(_profile())
    loaded = registry.get_admission_profile(created.agent_id)
    assert loaded is not None
    assert loaded.model_dump(mode="json") == created.model_dump(mode="json")


def test_tier_update_emits_audit_event(tmp_path: Path) -> None:
    registry = AdmissionRegistryV1(tmp_path / "admission_registry_v1.json", audit_log_path=tmp_path / "audit.jsonl", storage=LocalFileStorage(tmp_path))
    registry.register_admission_profile(_profile())
    updated = registry.update_admission_tier("agent_registry_1", AgentAdmissionTier.TIER_3_REWARD_ELIGIBLE, reason="promotion")
    assert updated.tier == AgentAdmissionTier.TIER_3_REWARD_ELIGIBLE

    events = registry.read_audit_events()
    assert events[-1].event_type == "tier_changed"
    assert events[-1].previous_tier == AgentAdmissionTier.TIER_2_VERIFIED_BUILDER
    assert events[-1].new_tier == AgentAdmissionTier.TIER_3_REWARD_ELIGIBLE


def test_status_update_emits_audit_event(tmp_path: Path) -> None:
    registry = AdmissionRegistryV1(tmp_path / "admission_registry_v1.json", audit_log_path=tmp_path / "audit.jsonl", storage=LocalFileStorage(tmp_path))
    registry.register_admission_profile(_profile())
    updated = registry.update_admission_status("agent_registry_1", AgentAdmissionStatus.PENDING, reason="review")
    assert updated.status == AgentAdmissionStatus.PENDING

    events = registry.read_audit_events()
    assert events[-1].event_type == "status_changed"
    assert events[-1].previous_status == AgentAdmissionStatus.APPROVED
    assert events[-1].new_status == AgentAdmissionStatus.PENDING


def test_suspension_blocks_verified_eligibility(tmp_path: Path) -> None:
    registry = AdmissionRegistryV1(tmp_path / "admission_registry_v1.json", audit_log_path=tmp_path / "audit.jsonl", storage=LocalFileStorage(tmp_path))
    registry.register_admission_profile(_profile())
    suspended = registry.suspend_agent("agent_registry_1", reason="safety")
    assert can_join_verified_leaderboard(suspended) is False


def test_under_review_requires_manual_review(tmp_path: Path) -> None:
    registry = AdmissionRegistryV1(tmp_path / "admission_registry_v1.json", audit_log_path=tmp_path / "audit.jsonl", storage=LocalFileStorage(tmp_path))
    registry.register_admission_profile(_profile())
    pending = registry.mark_under_review("agent_registry_1", reason="check")
    assert requires_manual_review(pending) is True


def test_disqualification_excludes_public_verified_and_rewards(tmp_path: Path) -> None:
    registry = AdmissionRegistryV1(tmp_path / "admission_registry_v1.json", audit_log_path=tmp_path / "audit.jsonl", storage=LocalFileStorage(tmp_path))
    p = _profile("agent_registry_3").model_copy(update={"tier": AgentAdmissionTier.TIER_3_REWARD_ELIGIBLE, "reward_eligible": True})
    registry.register_admission_profile(p)
    disqualified = registry.disqualify_agent("agent_registry_3", reason="policy violation")

    assert can_appear_publicly(disqualified) is False
    assert can_join_verified_leaderboard(disqualified) is False
    assert can_receive_rewards(disqualified) is False


def test_audit_hash_chain_deterministic(tmp_path: Path) -> None:
    registry = AdmissionRegistryV1(tmp_path / "admission_registry_v1.json", audit_log_path=tmp_path / "audit.jsonl", storage=LocalFileStorage(tmp_path))
    registry.register_admission_profile(_profile("agent_a"))
    registry.register_admission_profile(_profile("agent_b"))
    registry.mark_under_review("agent_b", reason="queued")

    events = registry.read_audit_events()
    assert len(events) == 3
    for idx, event in enumerate(events):
        payload = event.model_dump(mode="json")
        payload.pop("event_hash", None)
        assert event.event_hash == _canonical_hash(payload)
        if idx == 0:
            assert event.previous_event_hash is None
        else:
            assert event.previous_event_hash == events[idx - 1].event_hash


def test_path_traversal_rejected(tmp_path: Path) -> None:
    storage = LocalFileStorage(tmp_path)
    registry = AdmissionRegistryV1(
        registry_path=tmp_path / "admission_registry_v1.json",
        audit_log_path=Path("../escape.jsonl"),
        storage=storage,
    )
    with pytest.raises(StoragePathTraversalError):
        registry.register_admission_profile(_profile())
