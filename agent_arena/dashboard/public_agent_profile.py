from __future__ import annotations

import json
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.agent_connection_v1 import AgentHandshakeResponseV1
from agent_arena.contracts.agent_performance_scorecard_v1 import AgentPerformanceScorecardV1
from agent_arena.contracts.agent_performance_timeline_v1 import AgentPerformanceTimelineEntryV1, AgentPerformanceTimelineV1
from agent_arena.contracts.agent_registration_v1 import AgentProfileV1, AgentRegistrationSnapshotV1
from agent_arena.contracts.agent_runtime_adapter_v1 import AgentRuntimeAdapterCatalogV1
from agent_arena.contracts.public_agent_profile_v1 import (
    PublicAgentProfileBuildResultV1,
    PublicAgentProfileManifestV1,
    PublicAgentProfileStatusV1,
    PublicAgentProfileSummaryV1,
    PublicAgentProfileV1,
)
from agent_arena.contracts.public_leaderboard_v1 import PublicLeaderboardV1
from agent_arena.kernel.artifact_hashing import canonical_json_hash


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PUBLIC_AGENT_PROFILES_PATH = ROOT / "artifacts" / "public_agent_profile" / "public_agent_profiles.json"
DEFAULT_PUBLIC_AGENT_PROFILE_MANIFEST_PATH = ROOT / "artifacts" / "public_agent_profile" / "public_agent_profile_manifest.json"


def _timeline_recent_sort_key(entry: AgentPerformanceTimelineEntryV1) -> tuple:
    return (
        entry.created_at.isoformat(),
        entry.sequence_number,
        entry.timeline_entry_id,
    )


def _profile_sort_key(profile: PublicAgentProfileV1) -> str:
    return profile.agent_id


def _public_owner_id(agent: AgentProfileV1) -> str | None:
    if bool(agent.metadata.get("demo")) or str(agent.owner_id).startswith("owner_"):
        return agent.owner_id
    return None


def _handshake_pick(responses: list[AgentHandshakeResponseV1]) -> AgentHandshakeResponseV1 | None:
    if not responses:
        return None
    accepted = [row for row in responses if row.accepted]
    if accepted:
        return accepted[-1]
    return responses[-1]


def _status(*, scorecard_present: bool, leaderboard_present: bool, handshake_present: bool) -> PublicAgentProfileStatusV1:
    if scorecard_present and leaderboard_present and handshake_present:
        return PublicAgentProfileStatusV1(status="PUBLIC_ACTIVE", reason="Profile includes registration, runtime, handshake, scorecard, timeline, and leaderboard context.")
    return PublicAgentProfileStatusV1(
        status="PUBLIC_LIMITED",
        reason="Profile is partially populated while waiting for all aggregation sources.",
    )


def build_public_agent_profiles(
    *,
    registration_snapshot: AgentRegistrationSnapshotV1,
    runtime_adapter_catalog: AgentRuntimeAdapterCatalogV1,
    timeline: AgentPerformanceTimelineV1,
    scorecards: list[AgentPerformanceScorecardV1],
    leaderboard: PublicLeaderboardV1,
    handshake_responses: list[AgentHandshakeResponseV1] | None = None,
    recent_timeline_entry_limit: int = 10,
    generated_at: datetime | None = None,
) -> list[PublicAgentProfileV1]:
    ts = (generated_at or timeline.generated_at).astimezone(UTC).replace(microsecond=0)

    by_agent_profile = {row.agent_id: row for row in registration_snapshot.agents}
    runtime_spec_by_type = {row.runtime_type.value: row for row in runtime_adapter_catalog.specs}
    scorecard_by_agent = {row.agent_id: row for row in scorecards}
    leaderboard_by_agent = {row.agent_id: row for row in leaderboard.entries}

    handshake_by_agent: dict[str, list[AgentHandshakeResponseV1]] = defaultdict(list)
    for row in handshake_responses or []:
        handshake_by_agent[row.agent_id].append(row)

    timeline_by_agent: dict[str, list[AgentPerformanceTimelineEntryV1]] = defaultdict(list)
    for row in timeline.entries:
        timeline_by_agent[row.agent_id].append(row)

    agent_ids = sorted(
        set(by_agent_profile.keys())
        | set(scorecard_by_agent.keys())
        | set(leaderboard_by_agent.keys())
        | set(timeline_by_agent.keys())
        | set(handshake_by_agent.keys())
    )

    profiles: list[PublicAgentProfileV1] = []
    for agent_id in agent_ids:
        agent_profile = by_agent_profile.get(agent_id)
        scorecard = scorecard_by_agent.get(agent_id)
        leaderboard_entry = leaderboard_by_agent.get(agent_id)

        timeline_rows = sorted(timeline_by_agent.get(agent_id, []), key=_timeline_recent_sort_key, reverse=True)
        recent_timeline_entries = timeline_rows[: max(1, recent_timeline_entry_limit)]

        handshake = _handshake_pick(handshake_by_agent.get(agent_id, []))

        runtime_type = agent_profile.runtime_type.value if agent_profile else "UNKNOWN"
        runtime_spec = runtime_spec_by_type.get(runtime_type)

        runtime_adapter_summary = {
            "display_name": runtime_spec.display_name if runtime_spec else None,
            "short_description": runtime_spec.short_description if runtime_spec else None,
            "handshake_required": runtime_spec.handshake_requirement.required if runtime_spec else None,
            "connection_mode_count": len(runtime_spec.connection_modes) if runtime_spec else 0,
        }

        summary = PublicAgentProfileSummaryV1(
            runtime_adapter_display_name=runtime_spec.display_name if runtime_spec else None,
            runtime_adapter_short_description=runtime_spec.short_description if runtime_spec else None,
            runtime_adapter_connection_modes=sorted([mode.value for mode in (runtime_spec.connection_modes if runtime_spec else [])]),
            runtime_adapter_handshake_required=runtime_spec.handshake_requirement.required if runtime_spec else None,
            handshake_overview=(
                f"{handshake.connection_status.value} (protocol={handshake.protocol_version})"
                if handshake
                else "HANDSHAKE_NOT_AVAILABLE"
            ),
            latest_handshake=handshake,
        )

        badges = [leaderboard_entry.public_badge] if leaderboard_entry else []
        proof_readiness = scorecard.metrics.proof_readiness_flag if scorecard else False

        public_profile = PublicAgentProfileV1(
            profile_id=f"public_profile_{agent_id}",
            generated_at=ts,
            profile_hash="sha256:pending",
            agent_id=agent_id,
            display_name=agent_profile.display_name if agent_profile else agent_id,
            owner_id_public=_public_owner_id(agent_profile) if agent_profile else None,
            runtime_type=runtime_type,
            supported_arena_types=sorted([item.value for item in (agent_profile.supported_arena_types if agent_profile else [])]),
            capabilities=sorted([item.name for item in (agent_profile.capabilities if agent_profile else [])]),
            summary=summary,
            runtime_adapter_summary=runtime_adapter_summary,
            current_leaderboard_rank=leaderboard_entry.rank if leaderboard_entry else None,
            badges=badges,
            scorecard_metrics=scorecard.metrics if scorecard else None,
            recent_timeline_entries=recent_timeline_entries,
            proof_readiness_flag=proof_readiness,
            public_profile_status=_status(
                scorecard_present=scorecard is not None,
                leaderboard_present=leaderboard_entry is not None,
                handshake_present=handshake is not None,
            ),
            metadata={
                "public_view": True,
                "recent_timeline_entry_limit": max(1, recent_timeline_entry_limit),
            },
        )

        hash_payload = public_profile.model_dump(mode="json")
        hash_payload["profile_hash"] = None
        public_profile.profile_hash = canonical_json_hash(hash_payload)
        profiles.append(public_profile)

    profiles.sort(key=_profile_sort_key)
    return profiles


def build_public_agent_profile_manifest(
    *,
    profiles: list[PublicAgentProfileV1],
    profiles_hash: str,
    source_timeline_hash: str,
    source_scorecards_hash: str,
    source_leaderboard_hash: str,
    profiles_path: Path = DEFAULT_PUBLIC_AGENT_PROFILES_PATH,
    generated_at: datetime | None = None,
) -> PublicAgentProfileManifestV1:
    source_ts = generated_at or datetime.now(UTC)
    ts = source_ts.astimezone(UTC).replace(microsecond=0)
    payload = {
        "schema_version": "agent_arena.public_agent_profile_manifest.v1",
        "profiles_path": str(profiles_path),
        "profile_count": len(profiles),
        "agent_ids": [row.agent_id for row in profiles],
        "source_timeline_hash": source_timeline_hash,
        "source_scorecards_hash": source_scorecards_hash,
        "source_leaderboard_hash": source_leaderboard_hash,
        "profiles_hash": profiles_hash,
    }
    return PublicAgentProfileManifestV1(
        generated_at=ts,
        profiles_path=str(profiles_path),
        profile_count=len(profiles),
        agent_ids=payload["agent_ids"],
        source_timeline_hash=source_timeline_hash,
        source_scorecards_hash=source_scorecards_hash,
        source_leaderboard_hash=source_leaderboard_hash,
        profiles_hash=profiles_hash,
        manifest_hash=canonical_json_hash(payload),
    )


def export_public_agent_profiles(
    *,
    registration_snapshot: AgentRegistrationSnapshotV1,
    runtime_adapter_catalog: AgentRuntimeAdapterCatalogV1,
    timeline: AgentPerformanceTimelineV1,
    scorecards: list[AgentPerformanceScorecardV1],
    source_scorecards_hash: str,
    leaderboard: PublicLeaderboardV1,
    handshake_responses: list[AgentHandshakeResponseV1] | None = None,
    recent_timeline_entry_limit: int = 10,
    profiles_path: Path = DEFAULT_PUBLIC_AGENT_PROFILES_PATH,
    manifest_path: Path = DEFAULT_PUBLIC_AGENT_PROFILE_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> PublicAgentProfileBuildResultV1:
    ts = (generated_at or timeline.generated_at).astimezone(UTC).replace(microsecond=0)
    profiles = build_public_agent_profiles(
        registration_snapshot=registration_snapshot,
        runtime_adapter_catalog=runtime_adapter_catalog,
        timeline=timeline,
        scorecards=scorecards,
        leaderboard=leaderboard,
        handshake_responses=handshake_responses,
        recent_timeline_entry_limit=recent_timeline_entry_limit,
        generated_at=ts,
    )

    profiles_hash = canonical_json_hash({"profiles": [row.model_dump(mode="json") for row in profiles]})
    manifest = build_public_agent_profile_manifest(
        profiles=profiles,
        profiles_hash=profiles_hash,
        source_timeline_hash=timeline.timeline_hash,
        source_scorecards_hash=source_scorecards_hash,
        source_leaderboard_hash=leaderboard.leaderboard_hash,
        profiles_path=profiles_path,
        generated_at=ts,
    )

    payload = PublicAgentProfileBuildResultV1(
        generated_at=ts,
        profiles_hash=profiles_hash,
        profiles=profiles,
        manifest=manifest,
    )

    profiles_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    profiles_path.write_text(json.dumps(payload.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return payload
