from __future__ import annotations

import pytest

from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1


def test_valid_tiers() -> None:
    profile = AgentAdmissionProfileV1(
        agent_id="agent_1",
        tier="TIER_1_REGISTERED_SIGNED",
        status="APPROVED",
        reward_eligible=False,
    )
    assert profile.tier.value == "TIER_1_REGISTERED_SIGNED"


def test_invalid_tier_rejected() -> None:
    with pytest.raises(Exception):
        AgentAdmissionProfileV1(agent_id="agent_1", tier="BAD", status="APPROVED")


def test_demo_tier_cannot_be_reward_eligible() -> None:
    with pytest.raises(Exception):
        AgentAdmissionProfileV1(
            agent_id="agent_1",
            tier="TIER_0_LOCAL_DEMO",
            status="APPROVED",
            reward_eligible=True,
        )


def test_reward_tier_requires_reward_eligible() -> None:
    with pytest.raises(Exception):
        AgentAdmissionProfileV1(
            agent_id="agent_1",
            tier="TIER_3_REWARD_ELIGIBLE",
            status="APPROVED",
            reward_eligible=False,
        )
