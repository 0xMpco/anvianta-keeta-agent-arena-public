from __future__ import annotations

import os

from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1
from agent_arena.contracts.leaderboard_segmentation import LeaderboardCategory, ReputationEligibilityStatus
from agent_arena.kernel.admission_policy import can_join_verified_leaderboard


def minimum_rounds_required() -> int:
    raw = os.getenv("MIN_VERIFIED_ROUNDS", "30").strip()
    try:
        return max(1, int(raw))
    except ValueError:
        return 30


def _min_commit_reveal_ratio() -> float:
    raw = os.getenv("MIN_VERIFIED_COMMIT_REVEAL_RATIO", "0.7").strip()
    try:
        return min(1.0, max(0.0, float(raw)))
    except ValueError:
        return 0.7


def _min_signed_ratio() -> float:
    raw = os.getenv("MIN_SIGNED_DECISION_RATIO", "1.0").strip()
    try:
        return min(1.0, max(0.0, float(raw)))
    except ValueError:
        return 1.0


def confidence_warning(*, completed_rounds: int) -> str | None:
    if completed_rounds < minimum_rounds_required():
        return "Statistically limited: insufficient sample for verified leaderboard confidence."
    return None


def is_verified_leaderboard_eligible(
    *,
    admission: AgentAdmissionProfileV1,
    completed_rounds: int,
    signed_decision_ratio: float,
    commit_reveal_ratio: float,
    key_revoked: bool,
    holdout_eligible: bool | None = None,
) -> bool:
    status, _ = compute_reputation_eligibility(
        admission=admission,
        completed_rounds=completed_rounds,
        signed_decision_ratio=signed_decision_ratio,
        commit_reveal_ratio=commit_reveal_ratio,
        key_revoked=key_revoked,
        holdout_eligible=holdout_eligible,
    )
    return status in {ReputationEligibilityStatus.VERIFIED_ELIGIBLE, ReputationEligibilityStatus.VERIFIED_ACTIVE}


def compute_reputation_eligibility(
    *,
    admission: AgentAdmissionProfileV1,
    completed_rounds: int,
    signed_decision_ratio: float,
    commit_reveal_ratio: float,
    key_revoked: bool,
    holdout_eligible: bool | None = None,
) -> tuple[ReputationEligibilityStatus, LeaderboardCategory]:
    if key_revoked or not admission.signed_identity_required:
        return ReputationEligibilityStatus.DISQUALIFIED, LeaderboardCategory.EXPERIMENTAL
    if not can_join_verified_leaderboard(admission):
        return ReputationEligibilityStatus.EXPERIMENTAL_ONLY, LeaderboardCategory.EXPERIMENTAL
    if completed_rounds < minimum_rounds_required():
        return ReputationEligibilityStatus.INSUFFICIENT_SAMPLE, LeaderboardCategory.EXPERIMENTAL
    if signed_decision_ratio < _min_signed_ratio():
        return ReputationEligibilityStatus.EXPERIMENTAL_ONLY, LeaderboardCategory.EXPERIMENTAL
    if commit_reveal_ratio < _min_commit_reveal_ratio():
        return ReputationEligibilityStatus.INSUFFICIENT_SAMPLE, LeaderboardCategory.EXPERIMENTAL
    if holdout_eligible is False:
        return ReputationEligibilityStatus.EXPERIMENTAL_ONLY, LeaderboardCategory.EXPERIMENTAL
    return ReputationEligibilityStatus.VERIFIED_ACTIVE, LeaderboardCategory.VERIFIED
