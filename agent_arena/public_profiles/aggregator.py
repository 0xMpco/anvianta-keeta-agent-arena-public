from __future__ import annotations

"""Deterministic aggregator for unified public agent profiles.

Reads existing public artifacts (prediction market index, demo trading
leaderboard, external runner leaderboard) and emits a single combined
public-safe artifact for the frontend.

No private keys, no wallet addresses, no real-money fields. All inputs
are public-safe artifacts already produced by upstream pipelines.
"""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.public_agent_profile_unified_v1 import (
    PublicAgentProfilesLatest,
    PublicAgentProfileUnified,
)


ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = ROOT / "artifacts" / "public_exports" / "agent_profiles"
OUTPUT_PATH = ARTIFACT_DIR / "agent_profiles_latest.json"

PREDICTION_INDEX = ROOT / "artifacts" / "prediction_market" / "public" / "index.json"
PREDICTION_PROFILES = ROOT / "artifacts" / "prediction_market" / "public" / "agents" / "prediction_agent_profiles.json"
DEMO_LEADERBOARD = ROOT / "artifacts" / "demo_trading" / "tournament" / "public" / "demo_trading_public_leaderboard.json"
DEMO_SUMMARY = ROOT / "artifacts" / "demo_trading" / "tournament" / "public" / "demo_trading_public_summary.json"
EXT_LEADERBOARD = ROOT / "artifacts" / "external_runner" / "public" / "public_leaderboard.json"
EXT_PROFILES = ROOT / "artifacts" / "external_runner" / "public" / "public_agent_profiles.json"
EXT_SUMMARY = ROOT / "artifacts" / "external_runner" / "public" / "public_competition_summary.json"


def _load_json(path: Path) -> Any | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError:
        return None


def _profile_from_prediction(index: dict | None, profiles: list[dict] | None) -> list[PublicAgentProfileUnified]:
    if not index:
        return []
    top = index.get("top_3_agents") or []
    last_run = _parse_iso(index.get("generated_at"))
    profile_lookup = {p.get("agent_id"): p for p in (profiles or []) if isinstance(p, dict)}

    out: list[PublicAgentProfileUnified] = []
    for row in top:
        agent_id = row.get("agent_id")
        if not agent_id:
            continue
        profile = profile_lookup.get(agent_id, {})
        out.append(
            PublicAgentProfileUnified(
                agent_id=agent_id,
                agent_name=profile.get("display_name") or agent_id,
                agent_type="prediction",
                tournaments_joined=1,
                validated_submissions=int(row.get("participation_count") or 0),
                best_score=float(row.get("cumulative_score") or 0.0),
                proof_export_status="available" if index.get("proof_bundle_hash") else "pending",
                last_run_at=last_run,
                public_verification_status="validated",
                strategy_type=profile.get("strategy_type") or "prediction",
                author_name=profile.get("author_name") or None,
            )
        )
    return out


def _profile_from_demo_trading(leaderboard: Any, summary: dict | None) -> list[PublicAgentProfileUnified]:
    # Demo trading public artifact can be either a list of rows or a dict with top_3
    if isinstance(leaderboard, dict):
        rows = leaderboard.get("top_3") or leaderboard.get("rows") or []
        proof_hash = leaderboard.get("proof_bundle_hash") or (summary or {}).get("proof_bundle_hash")
        run_at = leaderboard.get("generated_at") or (summary or {}).get("generated_at")
    elif isinstance(leaderboard, list):
        rows = leaderboard
        proof_hash = (summary or {}).get("proof_bundle_hash")
        run_at = (summary or {}).get("generated_at")
    else:
        return []
    last_run = _parse_iso(run_at)
    proof_status = "available" if proof_hash else "pending"
    out: list[PublicAgentProfileUnified] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        agent_id = row.get("agent_id")
        if not agent_id:
            continue
        out.append(
            PublicAgentProfileUnified(
                agent_id=agent_id,
                agent_name=row.get("agent_name") or agent_id,
                agent_type="demo_trading",
                tournaments_joined=1,
                validated_submissions=int(row.get("trades_executed") or row.get("decisions") or 0),
                best_score=float(row.get("net_pnl") or row.get("score") or row.get("cumulative_score") or 0.0),
                proof_export_status=proof_status,
                last_run_at=last_run,
                public_verification_status="validated",
                strategy_type=row.get("strategy_type") or "demo_trading",
                author_name=row.get("author_name") or None,
            )
        )
    return out


def _profile_from_external_runner(
    leaderboard: list[dict] | None,
    profiles: list[dict] | None,
    summary: dict | None,
) -> list[PublicAgentProfileUnified]:
    if not leaderboard:
        return []
    last_run = _parse_iso((summary or {}).get("generated_at"))
    proof_status = "available" if (summary or {}).get("leaderboard_hash") else "pending"
    profile_lookup = {p.get("agent_id"): p for p in (profiles or []) if isinstance(p, dict)}

    out: list[PublicAgentProfileUnified] = []
    for row in leaderboard:
        agent_id = row.get("agent_id")
        if not agent_id:
            continue
        profile = profile_lookup.get(agent_id, {})
        out.append(
            PublicAgentProfileUnified(
                agent_id=agent_id,
                agent_name=row.get("agent_name") or profile.get("agent_name") or agent_id,
                agent_type="external_runner",
                tournaments_joined=1,
                validated_submissions=int(row.get("participation_count") or 0),
                best_score=float(row.get("cumulative_score") or 0.0),
                proof_export_status=proof_status,
                last_run_at=last_run,
                public_verification_status="validated",
                strategy_type=row.get("strategy_type") or profile.get("strategy_type") or "external",
                author_name=row.get("author_name") or profile.get("author_name") or None,
            )
        )
    return out


def _parse_iso(value: Any) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


# Public-safe field allowlist — used as defense-in-depth verification
ALLOWED_FIELDS = {
    "schema_version",
    "agent_id",
    "agent_name",
    "agent_type",
    "tournaments_joined",
    "validated_submissions",
    "best_score",
    "proof_export_status",
    "last_run_at",
    "public_verification_status",
    "strategy_type",
    "author_name",
}

# Defense-in-depth — substrings that must never appear
FORBIDDEN_FIELD_NAMES = {
    "private_key",
    "privatekey",
    "secret",
    "wallet_address",
    "wallet",
    "mnemonic",
    "seed_phrase",
    "api_key",
    "balance_usd",
    "real_balance",
    "exchange_account",
}


def build_unified_profiles() -> PublicAgentProfilesLatest:
    prediction_index = _load_json(PREDICTION_INDEX)
    prediction_profiles = _load_json(PREDICTION_PROFILES)
    demo_leaderboard = _load_json(DEMO_LEADERBOARD)
    demo_summary = _load_json(DEMO_SUMMARY)
    ext_leaderboard = _load_json(EXT_LEADERBOARD)
    ext_profiles = _load_json(EXT_PROFILES)
    ext_summary = _load_json(EXT_SUMMARY)

    profiles: list[PublicAgentProfileUnified] = []
    profiles.extend(_profile_from_prediction(prediction_index, prediction_profiles))
    profiles.extend(_profile_from_demo_trading(demo_leaderboard, demo_summary))
    profiles.extend(_profile_from_external_runner(ext_leaderboard, ext_profiles, ext_summary))

    # Sort deterministically by (agent_type, agent_id) so output is stable
    profiles.sort(key=lambda p: (p.agent_type, p.agent_id))

    return PublicAgentProfilesLatest(
        generated_at=datetime.now(UTC),
        profile_count=len(profiles),
        profiles=profiles,
    )


def write_unified_profiles(output_path: Path | None = None) -> dict:
    out = output_path or OUTPUT_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = build_unified_profiles()
    out.write_text(json.dumps(payload.model_dump(mode="json"), indent=2))
    return {
        "status": "OK",
        "profile_count": payload.profile_count,
        "output_path": str(out),
    }


def validate_unified_profiles_artifact(path: Path) -> dict:
    """Validate the on-disk unified profiles artifact.

    Returns a structured report. Never raises on user input.
    """
    errors: list[str] = []
    raw = _load_json(path)
    if raw is None:
        return {"valid": False, "errors": [f"missing_or_malformed:{path}"]}

    try:
        parsed = PublicAgentProfilesLatest.model_validate(raw)
    except Exception as exc:  # pydantic ValidationError + others
        return {"valid": False, "errors": [f"schema_error:{exc}"]}

    # Defense-in-depth: scan raw dict for forbidden field substrings
    raw_text = json.dumps(raw).lower()
    for forbidden in FORBIDDEN_FIELD_NAMES:
        if forbidden in raw_text:
            errors.append(f"forbidden_field_present:{forbidden}")

    for entry in raw.get("profiles", []):
        if not isinstance(entry, dict):
            errors.append("profile_must_be_object")
            continue
        unknown = set(entry.keys()) - ALLOWED_FIELDS
        if unknown:
            errors.append(f"unknown_fields:{sorted(unknown)}")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "profile_count": parsed.profile_count,
    }
