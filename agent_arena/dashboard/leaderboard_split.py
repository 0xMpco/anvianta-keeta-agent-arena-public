from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.agent_admission import AgentAdmissionStatus, AgentAdmissionTier
from agent_arena.contracts.leaderboard_segmentation import LeaderboardCategory, ReputationEligibilityStatus
from agent_arena.contracts.leaderboard_split import LeaderboardSplitArtifactV1, LeaderboardSplitEntryV1
from agent_arena.contracts.public_leaderboard_v1 import PublicLeaderboardV1
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.kernel.reward_policy import get_reward_mode

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LEADERBOARD_SPLIT_PATH = ROOT / "runtime" / "dashboard" / "leaderboard_split_latest.json"
DEFAULT_PUBLIC_LEADERBOARD_PATH = ROOT / "artifacts" / "public_leaderboard" / "public_leaderboard.json"


def _clamp_ratio(value: object, fallback: float) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return fallback


def _split_hash(artifact: LeaderboardSplitArtifactV1) -> str:
    payload = artifact.model_dump(mode="json")
    payload.pop("generated_at", None)
    payload.pop("artifact_hash", None)
    return canonical_json_hash(payload)


def _from_public_entry(entry: dict[str, object]) -> LeaderboardSplitEntryV1:
    holdout_eligible = entry.get("holdout_eligible")
    category = LeaderboardCategory(str(entry.get("leaderboard_category", "EXPERIMENTAL")))
    if holdout_eligible is False and category == LeaderboardCategory.VERIFIED:
        category = LeaderboardCategory.EXPERIMENTAL
    status = ReputationEligibilityStatus(str(entry.get("reputation_eligibility_status", "EXPERIMENTAL_ONLY")))
    try:
        admission_tier = AgentAdmissionTier(str(entry.get("admission_tier", "TIER_1_REGISTERED_SIGNED")))
    except Exception:
        admission_tier = AgentAdmissionTier.TIER_1_REGISTERED_SIGNED
    try:
        admission_status = AgentAdmissionStatus(str(entry.get("admission_status", "APPROVED")))
    except Exception:
        admission_status = AgentAdmissionStatus.APPROVED

    return LeaderboardSplitEntryV1(
        agent_id=str(entry.get("agent_id", "unknown_agent")),
        display_name=(str(entry.get("display_name")) if entry.get("display_name") is not None else None),
        leaderboard_category=category,
        eligibility_status=status,
        admission_tier=admission_tier,
        admission_status=admission_status,
        completed_rounds=int(entry.get("total_decisions", 0) or 0),
        signed_decision_ratio=_clamp_ratio(entry.get("signed_decision_ratio", 1.0), 1.0),
        commit_reveal_ratio=_clamp_ratio(entry.get("commit_reveal_ratio", 0.0), 0.0),
        confidence_warning=(str(entry.get("confidence_warning")) if entry.get("confidence_warning") else None),
        points_only_note="Points-only, non-monetary ranking.",
        public_visibility=bool(entry.get("public_visibility", True)),
    )


def build_leaderboard_split_artifact(
    *,
    public_leaderboard: PublicLeaderboardV1,
    generated_at: datetime | None = None,
) -> LeaderboardSplitArtifactV1:
    verified: list[LeaderboardSplitEntryV1] = []
    experimental: list[LeaderboardSplitEntryV1] = []
    internal: list[LeaderboardSplitEntryV1] = []
    research: list[LeaderboardSplitEntryV1] = []
    excluded: list[LeaderboardSplitEntryV1] = []

    for entry in public_leaderboard.entries:
        split_entry = _from_public_entry(entry.model_dump(mode="json"))
        if split_entry.admission_status == AgentAdmissionStatus.REJECTED:
            excluded.append(split_entry)
            continue
        if split_entry.eligibility_status == ReputationEligibilityStatus.DISQUALIFIED:
            excluded.append(split_entry)
            continue
        if split_entry.leaderboard_category == LeaderboardCategory.VERIFIED:
            verified.append(split_entry)
        elif split_entry.leaderboard_category == LeaderboardCategory.INTERNAL:
            internal.append(split_entry)
        elif split_entry.leaderboard_category == LeaderboardCategory.RESEARCH:
            research.append(split_entry)
        else:
            experimental.append(split_entry)

    artifact = LeaderboardSplitArtifactV1(
        generated_at=(generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0),
        artifact_hash="sha256:" + "0" * 64,
        source_leaderboard_hash=public_leaderboard.leaderboard_hash,
        verified_entries=verified,
        experimental_entries=experimental,
        internal_entries=internal,
        research_entries=research,
        excluded_entries=excluded,
        warnings=[
            "Verified does not imply profitability.",
            "Experimental entries are not public trust claims.",
        ],
        limitations=[
            "Verified means identity/sample/admission criteria met under current policy.",
            "Points-only semantics apply; no monetary reward claims are implied.",
        ],
        reward_policy_summary=f"{get_reward_mode().value}: points-only, non-monetary ranking.",
        admission_policy_summary="Verified requires approved non-demo admission tiers and no suspension/rejection.",
        minimum_sample_policy_summary="Insufficient sample size remains experimental until minimum rounds and proof ratios are met.",
    )
    return artifact.model_copy(update={"artifact_hash": _split_hash(artifact)})


def write_leaderboard_split_artifact(
    *,
    public_leaderboard: PublicLeaderboardV1,
    output_path: Path = DEFAULT_LEADERBOARD_SPLIT_PATH,
    generated_at: datetime | None = None,
) -> LeaderboardSplitArtifactV1:
    artifact = build_leaderboard_split_artifact(public_leaderboard=public_leaderboard, generated_at=generated_at)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(artifact.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return artifact


def read_latest_leaderboard_split(path: Path = DEFAULT_LEADERBOARD_SPLIT_PATH) -> LeaderboardSplitArtifactV1 | None:
    if not path.exists():
        return None
    return LeaderboardSplitArtifactV1.model_validate(json.loads(path.read_text(encoding="utf-8")))
