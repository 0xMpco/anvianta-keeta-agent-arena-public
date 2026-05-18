from __future__ import annotations

from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1
from agent_arena.kernel.admission_policy import (
    can_appear_publicly,
    can_join_verified_leaderboard,
    can_receive_rewards,
)
from agent_arena.kernel.reputation_gating import compute_reputation_eligibility


def _admission(tier: str = "TIER_2_VERIFIED_BUILDER", status: str = "APPROVED", reward_eligible: bool = False) -> AgentAdmissionProfileV1:
    return AgentAdmissionProfileV1(
        agent_id="agent_x",
        tier=tier,
        status=status,
        signed_identity_required=True,
        reward_eligible=reward_eligible,
    )


def test_low_sample_agent_remains_experimental() -> None:
    status, category = compute_reputation_eligibility(
        admission=_admission(),
        completed_rounds=5,
        signed_decision_ratio=1.0,
        commit_reveal_ratio=1.0,
        key_revoked=False,
    )
    assert category.value == "EXPERIMENTAL"
    assert status.value == "INSUFFICIENT_SAMPLE"


def test_verified_agent_crosses_threshold() -> None:
    status, category = compute_reputation_eligibility(
        admission=_admission(),
        completed_rounds=40,
        signed_decision_ratio=1.0,
        commit_reveal_ratio=1.0,
        key_revoked=False,
    )
    assert category.value == "VERIFIED"
    assert status.value == "VERIFIED_ACTIVE"


def test_revoked_key_agent_rejected() -> None:
    status, category = compute_reputation_eligibility(
        admission=_admission(),
        completed_rounds=40,
        signed_decision_ratio=1.0,
        commit_reveal_ratio=1.0,
        key_revoked=True,
    )
    assert status.value == "DISQUALIFIED"
    assert category.value == "EXPERIMENTAL"


def test_unsigned_agent_rejected() -> None:
    admission = _admission()
    admission.signed_identity_required = False
    status, category = compute_reputation_eligibility(
        admission=admission,
        completed_rounds=40,
        signed_decision_ratio=1.0,
        commit_reveal_ratio=1.0,
        key_revoked=False,
    )
    assert status.value == "DISQUALIFIED"
    assert category.value == "EXPERIMENTAL"


def test_insufficient_commit_reveal_participation_rejected() -> None:
    status, category = compute_reputation_eligibility(
        admission=_admission(),
        completed_rounds=40,
        signed_decision_ratio=1.0,
        commit_reveal_ratio=0.2,
        key_revoked=False,
    )
    assert status.value == "INSUFFICIENT_SAMPLE"
    assert category.value == "EXPERIMENTAL"


def test_tier_zero_cannot_appear_verified_or_rewards() -> None:
    demo = _admission(tier="TIER_0_LOCAL_DEMO", status="APPROVED", reward_eligible=False)
    assert can_join_verified_leaderboard(demo) is False
    assert can_receive_rewards(demo) is False


def test_revoked_or_suspended_handling() -> None:
    suspended = _admission(status="SUSPENDED", reward_eligible=True, tier="TIER_3_REWARD_ELIGIBLE")
    assert can_appear_publicly(suspended) is False
    assert can_receive_rewards(suspended) is False
