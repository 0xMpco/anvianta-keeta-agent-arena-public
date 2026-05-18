from __future__ import annotations

from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1, AgentAdmissionTier
from agent_arena.contracts.reward_policy import RewardModeV1, RewardPolicyV1


def get_reward_policy() -> RewardPolicyV1:
    return RewardPolicyV1(
        reward_mode=RewardModeV1.DEMO_POINTS_ONLY,
        token_rewards_enabled=False,
        external_payouts_enabled=False,
        notes=["Points-only evaluation mode."],
        restrictions=[
            "No token rewards.",
            "No external payouts.",
            "Non-monetary ranking only.",
        ],
    )


def get_reward_mode() -> RewardModeV1:
    return get_reward_policy().reward_mode


def is_token_reward_enabled() -> bool:
    return get_reward_policy().token_rewards_enabled


def is_external_reward_enabled() -> bool:
    return get_reward_policy().external_payouts_enabled


def validate_reward_eligibility(*, admission: AgentAdmissionProfileV1, requested_payout_mode: str | None = None) -> tuple[bool, str]:
    policy = get_reward_policy()
    if policy.token_rewards_enabled or policy.external_payouts_enabled:
        return False, "unsupported runtime policy state"
    if requested_payout_mode and requested_payout_mode.lower() not in {"points", "none", "non_monetary"}:
        return False, "unsupported payout mode in points-only runtime"
    if admission.tier == AgentAdmissionTier.TIER_0_LOCAL_DEMO:
        return False, "demo agents are points-only and not reward eligible"
    if not admission.reward_eligible:
        return False, "admission profile not reward eligible"
    return False, "runtime reward payouts disabled; points-only"
