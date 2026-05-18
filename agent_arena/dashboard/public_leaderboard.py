from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.agent_performance_scorecard_v1 import AgentPerformanceScorecardV1
from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1
from agent_arena.contracts.leaderboard_segmentation import LeaderboardCategory, ReputationEligibilityStatus
from agent_arena.contracts.statistical_confidence import ConfidenceLevel, LeaderboardClaimLevel, VerifiedExperimentalFlag
from agent_arena.contracts.public_leaderboard_v1 import (
    PublicLeaderboardBadgeV1,
    PublicLeaderboardBuildResultV1,
    PublicLeaderboardEntryV1,
    PublicLeaderboardManifestV1,
    PublicLeaderboardV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.kernel.admission_policy import resolve_admission_profile
from agent_arena.kernel.reputation_gating import compute_reputation_eligibility, confidence_warning
from agent_arena.kernel.reward_policy import get_reward_mode
from agent_arena.registration.admission_registry import AdmissionRegistryV1


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PUBLIC_LEADERBOARD_PATH = ROOT / "artifacts" / "public_leaderboard" / "public_leaderboard.json"
DEFAULT_PUBLIC_LEADERBOARD_MANIFEST_PATH = ROOT / "artifacts" / "public_leaderboard" / "public_leaderboard_manifest.json"


def _round_metric(value: float) -> float:
    return round(value, 6)


def _scorecard_sort_key(scorecard: AgentPerformanceScorecardV1) -> tuple[float, float, float, str]:
    return (
        -scorecard.metrics.placeholder_performance_score,
        -scorecard.metrics.reliability_score,
        -scorecard.metrics.activity_score,
        scorecard.agent_id,
    )


def _badge(*, rank: int, reliability_score: float, activity_score: float, proof_readiness_flag: bool) -> PublicLeaderboardBadgeV1:
    if rank == 1:
        return PublicLeaderboardBadgeV1(badge="TOP_AGENT", tier_placeholder="gold")
    if reliability_score >= 80:
        return PublicLeaderboardBadgeV1(badge="RELIABLE", tier_placeholder="silver")
    if activity_score >= 50:
        return PublicLeaderboardBadgeV1(badge="ACTIVE", tier_placeholder="bronze")
    if proof_readiness_flag:
        return PublicLeaderboardBadgeV1(badge="PROOF_READY", tier_placeholder="proof")
    return PublicLeaderboardBadgeV1(badge="NEW_AGENT", tier_placeholder="starter")


def _display_name(scorecard: AgentPerformanceScorecardV1) -> str:
    maybe = scorecard.metadata.get("display_name") or scorecard.metadata.get("agent_display_name")
    if isinstance(maybe, str) and maybe.strip():
        return maybe.strip()
    return scorecard.agent_id


def _arena_type(scorecard: AgentPerformanceScorecardV1) -> str | None:
    maybe = scorecard.metadata.get("arena_type") or scorecard.metadata.get("arena")
    if isinstance(maybe, str) and maybe.strip():
        return maybe.strip()
    return None


def _resolve_holdout_fields(row: AgentPerformanceScorecardV1) -> dict[str, object]:
    md = row.metadata
    holdout_eligible_raw = md.get("holdout_eligible")
    holdout_eligible = bool(holdout_eligible_raw) if isinstance(holdout_eligible_raw, bool) else None
    holdout_status = str(md.get("holdout_status") or ("VERIFIED_ELIGIBLE" if holdout_eligible is True else "EXPERIMENTAL_ONLY" if holdout_eligible is False else "UNSPECIFIED"))
    holdout_manifest_hash = md.get("holdout_manifest_hash")
    holdout_reason = md.get("holdout_reason")
    return {
        "holdout_eligible": holdout_eligible,
        "holdout_status": holdout_status,
        "holdout_manifest_hash": str(holdout_manifest_hash) if isinstance(holdout_manifest_hash, str) and holdout_manifest_hash.strip() else None,
        "holdout_reason": str(holdout_reason) if isinstance(holdout_reason, str) and holdout_reason.strip() else None,
    }


def _wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    if n <= 0:
        return None, None
    phat = max(0.0, min(1.0, successes / n))
    denom = 1.0 + (z * z / n)
    centre = phat + (z * z / (2.0 * n))
    margin = z * ((phat * (1.0 - phat) + (z * z / (4.0 * n))) / n) ** 0.5
    return (round(max(0.0, (centre - margin) / denom), 6), round(min(1.0, (centre + margin) / denom), 6))


def _confidence_from_row(
    *,
    row: AgentPerformanceScorecardV1,
    category: LeaderboardCategory,
    min_required_sample: int,
) -> dict[str, object]:
    sample_size = max(0, int(row.metrics.total_decisions))
    min_met = sample_size >= min_required_sample

    if sample_size <= 0:
        score_volatility = None
    else:
        score_volatility = round((100.0 - float(row.metrics.reliability_score)) / 100.0, 6)

    # Conservative defaults: unavailable fields are explicit nulls.
    if sample_size > 0:
        win_rate = max(0.0, min(1.0, float(row.metrics.accepted_decisions) / sample_size))
        ci_low, ci_high = _wilson_interval(int(row.metrics.accepted_decisions), sample_size)
    else:
        win_rate = None
        ci_low, ci_high = None, None
    average_score = round(float(row.metrics.placeholder_performance_score), 6)
    drawdown_proxy = None

    if not min_met:
        level: ConfidenceLevel = "insufficient_sample"
        reason = f"Sample size {sample_size} is below required minimum {min_required_sample}."
        warning = "Statistically limited: insufficient sample for verified confidence."
        band = "wide"
    else:
        # Still conservative: require stronger reliability/activity to move beyond low.
        reliability = float(row.metrics.reliability_score)
        activity = float(row.metrics.activity_score)
        if reliability >= 85.0 and activity >= 60.0:
            level = "high"
            reason = "Minimum sample met with strong reliability and activity."
            band = "narrow"
        elif reliability >= 70.0 and activity >= 40.0:
            level = "medium"
            reason = "Minimum sample met with moderate reliability and activity."
            band = "moderate"
        else:
            level = "low"
            reason = "Minimum sample met, but reliability/activity remain limited."
            band = "wide"
        warning = None

    verified_flag: VerifiedExperimentalFlag = "verified_candidate" if category == LeaderboardCategory.VERIFIED and min_met else "experimental"
    claim_level: LeaderboardClaimLevel = "experimental"
    if category == LeaderboardCategory.VERIFIED and min_met:
        claim_level = "verified_display_eligible"
    elif category == LeaderboardCategory.EXPERIMENTAL and min_met:
        claim_level = "holdout_eligible"
    elif category == LeaderboardCategory.EXPERIMENTAL:
        claim_level = "demo"

    return {
        "sample_size": sample_size,
        "min_sample_size_required": min_required_sample,
        "min_sample_size_met": min_met,
        "confidence_level": level,
        "confidence_reason": reason,
        "statistical_warning": warning,
        "verified_display_eligible": bool(category == LeaderboardCategory.VERIFIED and min_met),
        "leaderboard_claim_level": claim_level,
        "verified_vs_experimental_flag": verified_flag,
        "confidence_band": band,
        "confidence_interval_low": ci_low,
        "confidence_interval_high": ci_high,
        "confidence_method": "wilson_interval_on_accepted_decisions_plus_min_sample_v1",
        "win_rate": win_rate,
        "average_score": average_score,
        "score_volatility": score_volatility,
        "drawdown_proxy": drawdown_proxy,
    }


def build_public_leaderboard(
    *,
    scorecards: list[AgentPerformanceScorecardV1],
    source_scorecards_hash: str,
    generated_at: datetime | None = None,
    admission_registry: AdmissionRegistryV1 | None = None,
) -> PublicLeaderboardV1:
    ts = (generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)

    ranked_scorecards = sorted(scorecards, key=_scorecard_sort_key)
    min_required_sample = max(1, int(os.getenv("MIN_VERIFIED_ROUNDS", "30")))
    entries: list[PublicLeaderboardEntryV1] = []
    for index, row in enumerate(ranked_scorecards, start=1):
        metrics = row.metrics
        holdout = _resolve_holdout_fields(row)
        try:
            admission_from_scorecard = AgentAdmissionProfileV1(
                agent_id=row.agent_id,
                tier=str(row.metadata.get("admission_tier") or "TIER_1_REGISTERED_SIGNED"),
                status=str(row.metadata.get("admission_status") or "APPROVED"),
                signed_identity_required=bool(row.metadata.get("signed_identity_required", True)),
                reward_eligible=bool(row.metadata.get("reward_eligible", False)),
            )
        except Exception:
            admission_from_scorecard = AgentAdmissionProfileV1(
                agent_id=row.agent_id,
                tier="TIER_1_REGISTERED_SIGNED",
                status="APPROVED",
                signed_identity_required=True,
                reward_eligible=False,
            )
        admission = resolve_admission_profile(agent_id=row.agent_id, registry=admission_registry)
        if admission_registry is None:
            admission = admission_from_scorecard
        eligibility, category = compute_reputation_eligibility(
            admission=admission,
            completed_rounds=int(metrics.total_decisions),
            signed_decision_ratio=float(row.metadata.get("signed_decision_ratio", 1.0)),
            commit_reveal_ratio=float(row.metadata.get("commit_reveal_ratio", 0.0)),
            key_revoked=bool(row.metadata.get("key_revoked", False)),
            holdout_eligible=holdout["holdout_eligible"],
        )
        visibility = "PUBLIC_VERIFIED" if category == LeaderboardCategory.VERIFIED else "PUBLIC_EXPERIMENTAL"
        if category == LeaderboardCategory.INTERNAL:
            visibility = "PRIVATE_INTERNAL"
        note = "Points-only, non-monetary ranking."
        if category == LeaderboardCategory.EXPERIMENTAL:
            note = "Experimental leaderboard only; points-only and non-monetary."
        confidence = _confidence_from_row(
            row=row,
            category=category,
            min_required_sample=min_required_sample,
        )
        entries.append(
            PublicLeaderboardEntryV1(
                rank=index,
                agent_id=row.agent_id,
                display_name=_display_name(row),
                arena_type=_arena_type(row),
                placeholder_performance_score=_round_metric(metrics.placeholder_performance_score),
                reliability_score=_round_metric(metrics.reliability_score),
                activity_score=_round_metric(metrics.activity_score),
                execution_success_rate=_round_metric(metrics.execution_success_rate),
                total_decisions=metrics.total_decisions,
                accepted_decisions=metrics.accepted_decisions,
                rejected_decisions=metrics.rejected_decisions,
                executed_simulations=metrics.executed_local_simulations,
                proof_readiness_flag=metrics.proof_readiness_flag,
                public_badge=_badge(
                    rank=index,
                    reliability_score=metrics.reliability_score,
                    activity_score=metrics.activity_score,
                    proof_readiness_flag=metrics.proof_readiness_flag,
                ),
                leaderboard_category=category,
                reputation_eligibility_status=eligibility,
                admission_tier=admission.tier,
                admission_status=admission.status,
                signed_decision_ratio=float(row.metadata.get("signed_decision_ratio", 1.0)),
                commit_reveal_ratio=float(row.metadata.get("commit_reveal_ratio", 0.0)),
                public_visibility=(category != LeaderboardCategory.INTERNAL),
                holdout_eligible=holdout["holdout_eligible"],
                holdout_status=str(holdout["holdout_status"]),
                holdout_manifest_hash=holdout["holdout_manifest_hash"],
                holdout_reason=holdout["holdout_reason"],
                leaderboard_visibility=visibility,
                confidence_warning=confidence_warning(completed_rounds=int(metrics.total_decisions)),
                confidence_level=confidence["confidence_level"],
                confidence_interval_low=confidence["confidence_interval_low"],
                confidence_interval_high=confidence["confidence_interval_high"],
                confidence_method=str(confidence["confidence_method"]),
                sample_size=int(confidence["sample_size"]),
                min_sample_size_required=int(confidence["min_sample_size_required"]),
                min_sample_size_met=bool(confidence["min_sample_size_met"]),
                confidence_reason=str(confidence["confidence_reason"]),
                statistical_warning=(str(confidence["statistical_warning"]) if confidence["statistical_warning"] else None),
                leaderboard_claim_level=confidence["leaderboard_claim_level"],
                verified_display_eligible=bool(confidence["verified_display_eligible"]),
                verified_vs_experimental_flag=confidence["verified_vs_experimental_flag"],
                reward_eligibility_note=note,
            )
        )

    leaderboard_hash = canonical_json_hash({"entries": [entry.model_dump(mode="json") for entry in entries]})
    return PublicLeaderboardV1(
        generated_at=ts,
        leaderboard_hash=leaderboard_hash,
        source_scorecards_hash=source_scorecards_hash,
        entries=entries,
        metadata={
            "ranking_formula_version": "public_leaderboard_v1",
            "sort_order": "placeholder_performance_score_desc,reliability_score_desc,activity_score_desc,agent_id_asc",
            "badge_rules_version": "public_leaderboard_badges_v1",
            "reward_mode": get_reward_mode().value,
            "token_rewards_enabled": False,
            "external_payouts_enabled": False,
            "leaderboard_semantics": "points_only_non_monetary",
            "holdout_policy": "holdout_eligibility_controls_verified_visibility",
            "decision_context_schema_version": "agent_arena.agent_decision_context.v1",
            "decision_context_visibility": "reviewer_visible_when_artifacts_include_context",
            "decision_context_note": "Evidence/transparency context only; no profitability, production, or execution claim.",
            "confidence_method": "wilson_interval_on_accepted_decisions_plus_min_sample_v1",
            "confidence_limitation": "VERIFIED display eligibility does not imply alpha, profitability, or strong strategy quality.",
        },
    )


def build_public_leaderboard_manifest(
    *,
    leaderboard: PublicLeaderboardV1,
    leaderboard_path: Path = DEFAULT_PUBLIC_LEADERBOARD_PATH,
    generated_at: datetime | None = None,
) -> PublicLeaderboardManifestV1:
    ts = (generated_at or leaderboard.generated_at).astimezone(UTC).replace(microsecond=0)
    payload = {
        "schema_version": "agent_arena.public_leaderboard_manifest.v1",
        "leaderboard_path": str(leaderboard_path),
        "entry_count": len(leaderboard.entries),
        "source_scorecards_hash": leaderboard.source_scorecards_hash,
        "leaderboard_hash": leaderboard.leaderboard_hash,
    }
    return PublicLeaderboardManifestV1(
        generated_at=ts,
        leaderboard_path=str(leaderboard_path),
        entry_count=len(leaderboard.entries),
        source_scorecards_hash=leaderboard.source_scorecards_hash,
        leaderboard_hash=leaderboard.leaderboard_hash,
        manifest_hash=canonical_json_hash(payload),
    )


def export_public_leaderboard(
    *,
    scorecards: list[AgentPerformanceScorecardV1],
    source_scorecards_hash: str,
    leaderboard_path: Path = DEFAULT_PUBLIC_LEADERBOARD_PATH,
    manifest_path: Path = DEFAULT_PUBLIC_LEADERBOARD_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> PublicLeaderboardBuildResultV1:
    leaderboard = build_public_leaderboard(
        scorecards=scorecards,
        source_scorecards_hash=source_scorecards_hash,
        generated_at=generated_at,
    )
    manifest = build_public_leaderboard_manifest(
        leaderboard=leaderboard,
        leaderboard_path=leaderboard_path,
        generated_at=generated_at,
    )

    leaderboard_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    leaderboard_path.write_text(json.dumps(leaderboard.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return PublicLeaderboardBuildResultV1(leaderboard=leaderboard, manifest=manifest)
