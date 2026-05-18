from __future__ import annotations

from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1, AgentAdmissionStatus, AgentAdmissionTier
from agent_arena.registration.admission_registry import AdmissionRegistryV1


def _is_disqualified(admission: AgentAdmissionProfileV1) -> bool:
    return admission.status in {AgentAdmissionStatus.SUSPENDED, AgentAdmissionStatus.REJECTED}


def default_admission_profile(agent_id: str) -> AgentAdmissionProfileV1:
    return AgentAdmissionProfileV1(
        agent_id=agent_id,
        tier=AgentAdmissionTier.TIER_1_REGISTERED_SIGNED,
        status=AgentAdmissionStatus.PENDING,
        signed_identity_required=True,
        reward_eligible=False,
    )


def resolve_admission_profile(*, agent_id: str, registry: AdmissionRegistryV1 | None = None) -> AgentAdmissionProfileV1:
    if registry is None:
        return default_admission_profile(agent_id)
    profile = registry.get_admission_profile(agent_id)
    if profile is None:
        return default_admission_profile(agent_id)
    return profile


def can_join_verified_leaderboard(admission: AgentAdmissionProfileV1) -> bool:
    if _is_disqualified(admission):
        return False
    return admission.tier in {
        AgentAdmissionTier.TIER_2_VERIFIED_BUILDER,
        AgentAdmissionTier.TIER_3_REWARD_ELIGIBLE,
        AgentAdmissionTier.TIER_4_INSTITUTIONAL_PARTNER,
    }


def can_receive_rewards(admission: AgentAdmissionProfileV1) -> bool:
    if _is_disqualified(admission):
        return False
    return admission.tier in {
        AgentAdmissionTier.TIER_3_REWARD_ELIGIBLE,
        AgentAdmissionTier.TIER_4_INSTITUTIONAL_PARTNER,
    } and admission.reward_eligible


def can_export_public_bundle(admission: AgentAdmissionProfileV1) -> bool:
    if _is_disqualified(admission):
        return False
    return admission.tier != AgentAdmissionTier.TIER_0_LOCAL_DEMO


def can_appear_publicly(admission: AgentAdmissionProfileV1) -> bool:
    if _is_disqualified(admission):
        return False
    return admission.tier != AgentAdmissionTier.TIER_0_LOCAL_DEMO


def requires_manual_review(admission: AgentAdmissionProfileV1) -> bool:
    return admission.status == AgentAdmissionStatus.PENDING or admission.tier == AgentAdmissionTier.TIER_4_INSTITUTIONAL_PARTNER
