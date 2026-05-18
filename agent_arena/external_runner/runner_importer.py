from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.external_runner_v1 import (
    ExternalAgentProfile,
    ExternalRunnerContext,
    ExternalRunnerImportResult,
    ExternalRunnerSubmission,
    ExternalRunnerValidationResult,
)
from agent_arena.external_runner.submission_validator import (
    validate_all_submissions,
    _load_context_index,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash


ROOT = Path(__file__).resolve().parents[2]
CONTEXTS_DIR = ROOT / "artifacts" / "external_runner" / "contexts"
SUBMISSIONS_DIR = ROOT / "artifacts" / "external_runner" / "submissions"
RESULTS_DIR = ROOT / "artifacts" / "external_runner" / "results"
PUBLIC_DIR = ROOT / "artifacts" / "external_runner" / "public"

# Deterministic outcome schedule — same as context_exporter round definitions
_OUTCOMES: dict[str, dict[str, str]] = {
    "ext_round_001": {"BTC_UP_5M_R1": "YES", "ETH_UP_5M_R1": "YES"},
    "ext_round_002": {"BTC_UP_5M_R2": "NO", "ETH_UP_5M_R2": "YES"},
    "ext_round_003": {"BTC_UP_5M_R3": "YES", "ETH_UP_5M_R3": "NO"},
}

_ACTION_TO_OUTCOME = {"PREDICT_YES": "YES", "PREDICT_NO": "NO", "ABSTAIN": None}


@dataclass
class AgentRunState:
    cumulative_score: float = 0.0
    confidence_weighted_score: float = 0.0
    participation_count: int = 0
    correct_count: int = 0
    incorrect_count: int = 0
    abstain_count: int = 0
    streak_current: int = 0
    streak_best: int = 0


def _score_submission(sub: ExternalRunnerSubmission, ctx: ExternalRunnerContext) -> tuple[float, bool | None]:
    market_outcome = _OUTCOMES.get(sub.round_id, {}).get(ctx.market_id)
    if market_outcome is None:
        return 0.0, None  # unknown market, no score
    agent_prediction = _ACTION_TO_OUTCOME[sub.action]
    if agent_prediction is None:
        return 0.0, None  # ABSTAIN

    correct = agent_prediction == market_outcome
    if correct:
        score = 1.0 + sub.confidence
    else:
        score = -(1.0 + sub.confidence * 0.5)
    return round(score, 6), correct


def import_submissions(
    submissions_dir: Path | None = None,
    contexts_dir: Path | None = None,
    results_dir: Path | None = None,
    public_dir: Path | None = None,
    agent_profiles: list[ExternalAgentProfile] | None = None,
) -> dict:
    submissions_dir = submissions_dir or SUBMISSIONS_DIR
    contexts_dir = contexts_dir or CONTEXTS_DIR
    results_dir = results_dir or RESULTS_DIR
    public_dir = public_dir or PUBLIC_DIR

    results_dir.mkdir(parents=True, exist_ok=True)
    public_dir.mkdir(parents=True, exist_ok=True)

    validation_results = validate_all_submissions(submissions_dir, contexts_dir)
    context_index = _load_context_index(contexts_dir)

    valid_submissions: list[ExternalRunnerSubmission] = []
    agent_ids_accepted: list[str] = []
    agent_ids_rejected: list[str] = []

    for vr in validation_results:
        if vr.valid and vr.agent_id:
            path = submissions_dir / vr.submission_file
            raw = json.loads(path.read_text())
            sub = ExternalRunnerSubmission.model_validate(raw)
            valid_submissions.append(sub)
            if vr.agent_id not in agent_ids_accepted:
                agent_ids_accepted.append(vr.agent_id)
        else:
            if vr.agent_id and vr.agent_id not in agent_ids_rejected:
                agent_ids_rejected.append(vr.agent_id or "unknown")

    import_result = ExternalRunnerImportResult(
        imported_at=datetime.now(UTC),
        total_submissions=len(validation_results),
        valid_count=sum(1 for v in validation_results if v.valid),
        rejected_count=sum(1 for v in validation_results if not v.valid),
        agent_ids_accepted=sorted(set(agent_ids_accepted)),
        agent_ids_rejected=sorted(set(agent_ids_rejected)),
        validation_results=validation_results,
    )

    # Score agents
    agent_states: dict[str, AgentRunState] = {}
    scored_rows: list[dict] = []

    for sub in valid_submissions:
        ctx = context_index.get(sub.context_id)
        if ctx is None:
            continue
        score_delta, correct = _score_submission(sub, ctx)
        state = agent_states.setdefault(sub.agent_id, AgentRunState())

        if sub.action == "ABSTAIN":
            state.abstain_count += 1
        else:
            state.participation_count += 1
            state.cumulative_score += score_delta
            state.confidence_weighted_score += score_delta * sub.confidence
            if correct is True:
                state.correct_count += 1
                state.streak_current += 1
                state.streak_best = max(state.streak_best, state.streak_current)
            elif correct is False:
                state.incorrect_count += 1
                state.streak_current = 0

        scored_rows.append({
            "agent_id": sub.agent_id,
            "round_id": sub.round_id,
            "context_id": sub.context_id,
            "market_id": ctx.market_id,
            "action": sub.action,
            "confidence": sub.confidence,
            "score_delta": score_delta,
            "cumulative_score": round(state.cumulative_score, 6),
            "correct": correct,
        })

    # Build leaderboard
    leaderboard = []
    for rank, (agent_id, state) in enumerate(
        sorted(agent_states.items(), key=lambda kv: kv[1].cumulative_score, reverse=True),
        start=1,
    ):
        total_decisions = state.participation_count
        accuracy = round(state.correct_count / total_decisions, 6) if total_decisions > 0 else 0.0
        consistency = round(state.streak_best / max(total_decisions, 1), 6)
        leaderboard.append({
            "rank": rank,
            "agent_id": agent_id,
            "cumulative_score": round(state.cumulative_score, 6),
            "confidence_weighted_score": round(state.confidence_weighted_score, 6),
            "cumulative_accuracy": accuracy,
            "consistency_score": consistency,
            "participation_count": state.participation_count,
            "abstain_count": state.abstain_count,
            "correct_count": state.correct_count,
            "incorrect_count": state.incorrect_count,
            "streak_current": state.streak_current,
            "streak_best": state.streak_best,
        })

    # Proof hash
    leaderboard_hash = canonical_json_hash({"leaderboard": leaderboard})

    tournament_results = {
        "schema_version": "agent_arena.external_runner_tournament_results.v1",
        "tournament_id": "ext_runner_tournament_001",
        "season_id": "season_001",
        "generated_at": datetime.now(UTC).isoformat(),
        "agent_count": len(agent_states),
        "submission_count": len(valid_submissions),
        "leaderboard_hash": leaderboard_hash,
    }

    # Write artifacts
    (results_dir / "validation_results.json").write_text(
        json.dumps([v.model_dump(mode="json") for v in validation_results], indent=2)
    )
    (results_dir / "import_results.json").write_text(
        json.dumps(import_result.model_dump(mode="json"), indent=2)
    )
    (results_dir / "scored_rows.json").write_text(json.dumps(scored_rows, indent=2))
    (results_dir / "leaderboard.json").write_text(json.dumps(leaderboard, indent=2))
    (results_dir / "tournament_results.json").write_text(json.dumps(tournament_results, indent=2))

    # Public artifacts (no secrets, no paths)
    _write_public_artifacts(public_dir, leaderboard, agent_profiles, tournament_results, scored_rows)

    return {
        "import_result": import_result.model_dump(mode="json"),
        "leaderboard": leaderboard,
        "tournament_results": tournament_results,
        "paths": {
            "results_dir": str(results_dir),
            "public_dir": str(public_dir),
            "leaderboard_path": str(results_dir / "leaderboard.json"),
            "tournament_results_path": str(results_dir / "tournament_results.json"),
        },
    }


def _write_public_artifacts(
    public_dir: Path,
    leaderboard: list[dict],
    agent_profiles: list[ExternalAgentProfile] | None,
    tournament_results: dict,
    scored_rows: list[dict] | None = None,
) -> None:
    public_dir.mkdir(parents=True, exist_ok=True)

    profile_map: dict[str, dict] = {}
    if agent_profiles:
        for p in agent_profiles:
            profile_map[p.agent_id] = p.model_dump(mode="json")

    # Public leaderboard (no internal paths)
    public_leaderboard = []
    for entry in leaderboard:
        profile = profile_map.get(entry["agent_id"], {})
        public_leaderboard.append({
            "rank": entry["rank"],
            "agent_id": entry["agent_id"],
            "agent_name": profile.get("agent_name", entry["agent_id"]),
            "author_name": profile.get("author_name", "Unknown"),
            "strategy_type": profile.get("strategy_type", "Unknown"),
            "cumulative_score": entry["cumulative_score"],
            "cumulative_accuracy": entry["cumulative_accuracy"],
            "consistency_score": entry["consistency_score"],
            "participation_count": entry["participation_count"],
            "streak_best": entry["streak_best"],
        })

    (public_dir / "public_leaderboard.json").write_text(
        json.dumps(public_leaderboard, indent=2)
    )

    # Public agent profiles
    public_profiles = []
    for agent_id, profile in profile_map.items():
        safe_profile = {
            k: v for k, v in profile.items()
            if k not in ("registered_at",)
        }
        public_profiles.append(safe_profile)

    (public_dir / "public_agent_profiles.json").write_text(
        json.dumps(public_profiles, indent=2)
    )

    # Competition summary
    top = leaderboard[0] if leaderboard else None
    summary = {
        "schema_version": "agent_arena.external_runner_public_competition_summary.v1",
        "tournament_id": tournament_results["tournament_id"],
        "season_id": tournament_results["season_id"],
        "generated_at": tournament_results["generated_at"],
        "agent_count": tournament_results["agent_count"],
        "submission_count": tournament_results["submission_count"],
        "top_agent_id": top["agent_id"] if top else None,
        "top_agent_name": profile_map.get(top["agent_id"], {}).get("agent_name", top["agent_id"]) if top else None,
        "top_score": top["cumulative_score"] if top else None,
        "leaderboard_hash": tournament_results["leaderboard_hash"],
    }
    (public_dir / "public_competition_summary.json").write_text(
        json.dumps(summary, indent=2)
    )

    # Developer-flow mini example — one validated submission rendered safely
    example_row = None
    if scored_rows:
        # Pick the first scored row that produced a real (non-abstain) outcome
        for row in scored_rows:
            if row.get("correct") is not None:
                example_row = row
                break
        if example_row is None:
            example_row = scored_rows[0]
    example_artifact = {
        "schema_version": "agent_arena.external_runner_developer_flow_example.v1",
        "generated_at": tournament_results["generated_at"],
        "tournament_id": tournament_results["tournament_id"],
        "leaderboard_hash": tournament_results["leaderboard_hash"],
        "example": None,
    }
    if example_row is not None:
        profile = profile_map.get(example_row["agent_id"], {})
        example_artifact["example"] = {
            "agent_id": example_row["agent_id"],
            "agent_name": profile.get("agent_name", example_row["agent_id"]),
            "strategy_type": profile.get("strategy_type", "external"),
            "round_id": example_row["round_id"],
            "context_id": example_row["context_id"],
            "market_id": example_row["market_id"],
            "action": example_row["action"],
            "confidence": example_row["confidence"],
            "score_delta": example_row["score_delta"],
            "correct": example_row["correct"],
            "validation_status": "validated",
        }
    (public_dir / "public_developer_flow_example.json").write_text(
        json.dumps(example_artifact, indent=2)
    )

    # Competitor card markdown
    lines = [
        "# ANVIANTA External Runner — Competition Card",
        "",
        f"**Tournament:** {tournament_results['tournament_id']}",
        f"**Season:** {tournament_results['season_id']}",
        f"**Generated:** {tournament_results['generated_at']}",
        f"**Agents competed:** {tournament_results['agent_count']}",
        "",
        "## Leaderboard",
        "",
        "| Rank | Agent | Score | Accuracy | Streak |",
        "|------|-------|-------|----------|--------|",
    ]
    for entry in public_leaderboard:
        lines.append(
            f"| {entry['rank']} | {entry['agent_name']} | {entry['cumulative_score']:.3f} | "
            f"{entry['cumulative_accuracy']:.2%} | {entry['streak_best']} |"
        )
    lines += [
        "",
        f"**Leaderboard hash:** `{tournament_results['leaderboard_hash']}`",
        "",
        "_Deterministic. Locally reproducible. No real money._",
    ]
    (public_dir / "public_competition_card.md").write_text("\n".join(lines))
