from __future__ import annotations

from enum import Enum


class LeaderboardCategory(str, Enum):
    EXPERIMENTAL = "EXPERIMENTAL"
    VERIFIED = "VERIFIED"
    INTERNAL = "INTERNAL"
    RESEARCH = "RESEARCH"


class ReputationEligibilityStatus(str, Enum):
    INSUFFICIENT_SAMPLE = "INSUFFICIENT_SAMPLE"
    EXPERIMENTAL_ONLY = "EXPERIMENTAL_ONLY"
    VERIFIED_ELIGIBLE = "VERIFIED_ELIGIBLE"
    VERIFIED_ACTIVE = "VERIFIED_ACTIVE"
    DISQUALIFIED = "DISQUALIFIED"
