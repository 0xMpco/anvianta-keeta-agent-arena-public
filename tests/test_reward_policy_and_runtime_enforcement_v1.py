from __future__ import annotations

from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1
from agent_arena.kernel.reward_policy import (
    get_reward_mode,
    is_external_reward_enabled,
    is_token_reward_enabled,
    validate_reward_eligibility,
)


def test_token_reward_mode_disabled_by_default() -> None:
    assert get_reward_mode().value == "DEMO_POINTS_ONLY"
    assert is_token_reward_enabled() is False
    assert is_external_reward_enabled() is False


def test_demo_agents_rejected_for_reward_eligibility() -> None:
    admission = AgentAdmissionProfileV1(
        agent_id="agent_0",
        tier="TIER_0_LOCAL_DEMO",
        status="APPROVED",
        reward_eligible=False,
    )
    ok, reason = validate_reward_eligibility(admission=admission)
    assert ok is False
    assert "demo agents" in reason


def test_reward_validation_rejects_unsupported_payout_mode() -> None:
    admission = AgentAdmissionProfileV1(
        agent_id="agent_3",
        tier="TIER_3_REWARD_ELIGIBLE",
        status="APPROVED",
        reward_eligible=True,
    )
    ok, reason = validate_reward_eligibility(admission=admission, requested_payout_mode="token")
    assert ok is False
    assert "unsupported payout mode" in reason
