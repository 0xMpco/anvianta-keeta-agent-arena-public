from __future__ import annotations

from pathlib import Path

import pytest

from agent_arena.contracts.admission_governance import AdmissionOperatorRole
from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1, AgentAdmissionStatus, AgentAdmissionTier
from agent_arena.registration.admission_governance import (
    AdmissionGovernanceStoreV1,
    governed_disqualify_agent,
    governed_suspend_agent,
    sign_governance_action,
    verify_governance_action_signature,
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


def _setup(tmp_path: Path) -> tuple[AdmissionRegistryV1, AdmissionGovernanceStoreV1]:
    storage = LocalFileStorage(tmp_path)
    registry = AdmissionRegistryV1(tmp_path / "admission_registry_v1.json", audit_log_path=tmp_path / "admission_audit_v1.jsonl", storage=storage)
    governance = AdmissionGovernanceStoreV1(actions_path=tmp_path / "governance_actions.jsonl", disputes_path=tmp_path / "disputes.jsonl", storage=storage)
    return registry, governance


def test_governance_action_hash_chain_deterministic(tmp_path: Path) -> None:
    _, governance = _setup(tmp_path)
    a1 = governance.create_governance_action(
        agent_id="agent_registry_1",
        action_type="MARK_UNDER_REVIEW",
        operator_id="reviewer_1",
        operator_role=AdmissionOperatorRole.REVIEWER,
        reason="manual triage",
    )
    governance.append_governance_action(a1)

    a2 = governance.create_governance_action(
        agent_id="agent_registry_1",
        action_type="SUSPEND_AGENT",
        operator_id="operator_1",
        operator_role=AdmissionOperatorRole.OPERATOR,
        reason="safety hold",
    )
    governance.append_governance_action(a2)

    rows = governance.read_governance_actions("agent_registry_1")
    assert rows[1].previous_action_hash == rows[0].action_hash
    assert rows[0].action_hash.startswith("sha256:")


def test_governed_suspend_updates_admission_and_emits_action(tmp_path: Path) -> None:
    registry, governance = _setup(tmp_path)
    registry.register_admission_profile(_profile("agent_registry_2"))
    status = governed_suspend_agent(
        registry=registry,
        governance=governance,
        agent_id="agent_registry_2",
        operator_id="security_reviewer_1",
        operator_role=AdmissionOperatorRole.SECURITY_REVIEWER,
        reason="policy signal",
        evidence_refs=["runtime/research/similarity_evidence/case_1.json"],
    )
    assert status == AgentAdmissionStatus.SUSPENDED
    updated = registry.get_admission_profile("agent_registry_2")
    assert updated is not None and updated.status == AgentAdmissionStatus.SUSPENDED
    actions = governance.read_governance_actions("agent_registry_2")
    assert actions[-1].action_type == "SUSPEND_AGENT"


def test_governed_disqualify_updates_admission_and_emits_action(tmp_path: Path) -> None:
    registry, governance = _setup(tmp_path)
    registry.register_admission_profile(_profile("agent_registry_3"))
    status = governed_disqualify_agent(
        registry=registry,
        governance=governance,
        agent_id="agent_registry_3",
        operator_id="institutional_reviewer_1",
        operator_role=AdmissionOperatorRole.INSTITUTIONAL_REVIEWER,
        reason="institutional policy breach",
    )
    assert status == AgentAdmissionStatus.REJECTED
    updated = registry.get_admission_profile("agent_registry_3")
    assert updated is not None and updated.status == AgentAdmissionStatus.REJECTED
    actions = governance.read_governance_actions("agent_registry_3")
    assert actions[-1].action_type == "DISQUALIFY_AGENT"


def test_dispute_open_and_resolve(tmp_path: Path) -> None:
    _, governance = _setup(tmp_path)
    action = governance.create_governance_action(
        agent_id="agent_registry_4",
        action_type="MARK_UNDER_REVIEW",
        operator_id="reviewer_1",
        operator_role=AdmissionOperatorRole.REVIEWER,
        reason="needs review",
    )
    governance.append_governance_action(action)
    dispute = governance.open_dispute(
        agent_id="agent_registry_4",
        disputed_action_id=action.action_id,
        submitted_by="owner_1",
        reason="contesting basis",
    )
    resolved = governance.resolve_dispute(dispute_id=dispute.dispute_id, resolution="review completed")
    assert resolved.status == "RESOLVED"
    assert resolved.resolution == "review completed"


def test_invalid_agent_id_rejected(tmp_path: Path) -> None:
    _, governance = _setup(tmp_path)
    with pytest.raises(ValueError):
        governance.create_governance_action(
            agent_id="../bad",
            action_type="SUSPEND_AGENT",
            operator_id="op_1",
            operator_role=AdmissionOperatorRole.OPERATOR,
            reason="bad",
        )


def test_path_traversal_rejected(tmp_path: Path) -> None:
    storage = LocalFileStorage(tmp_path)
    governance = AdmissionGovernanceStoreV1(
        actions_path=tmp_path / "governance_actions.jsonl",
        disputes_path=Path("../escape_disputes.jsonl"),
        storage=storage,
    )
    with pytest.raises((StoragePathTraversalError, ValueError)):
        governance.open_dispute(
            agent_id="agent_registry_5",
            disputed_action_id="govact_x",
            submitted_by="owner_2",
            reason="path check",
        )


def test_optional_signature_verification_when_cryptography_available(tmp_path: Path) -> None:
    pytest.importorskip("cryptography")
    from agent_arena.identity.ed25519_keys import generate_ed25519_keypair

    _, governance = _setup(tmp_path)
    action = governance.create_governance_action(
        agent_id="agent_registry_6",
        action_type="MARK_UNDER_REVIEW",
        operator_id="reviewer_1",
        operator_role=AdmissionOperatorRole.REVIEWER,
        reason="signature test",
    )
    keypair = generate_ed25519_keypair()
    signed = sign_governance_action(action=action, private_key_b64=keypair["private_key"], public_key_id="gov_pk_1")
    assert verify_governance_action_signature(action=signed, public_key_b64=keypair["public_key"]) is True
