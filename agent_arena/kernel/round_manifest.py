from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.round_manifest import RoundManifestV1
from agent_arena.kernel.artifact_hashing import build_manifest_hash, canonical_json_hash, sha256_file


def _utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _load_round_id(path: Path) -> str:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rid = str(payload.get("round_id") or "").strip()
    if not rid:
        raise ValueError(f"round_id missing in {path}")
    return rid


def _config_payload(config: dict[str, Any]) -> dict[str, Any]:
    return json.loads(json.dumps(config, sort_keys=True, ensure_ascii=True))


def build_round_manifest(
    *,
    context_fixture_path: Path,
    decisions_path: Path,
    orders_path: Path,
    fills_path: Path,
    account_snapshots_path: Path,
    agent_registry_path: Path,
    leaderboard_path: Path,
    paper_round_result_path: Path,
    config: dict[str, Any] | None = None,
    previous_round_manifest_hash: str | None = None,
) -> RoundManifestV1:
    cfg = _config_payload(config or {})
    manifest_data: dict[str, Any] = {
        "schema_version": "agent_arena.round_manifest.v1",
        "round_id": _load_round_id(paper_round_result_path),
        "generated_at": _utc_now_iso(),
        "arena_mode": "SIGNAL_ARENA_V1",
        "context_fixture_path": str(context_fixture_path),
        "context_fixture_sha256": sha256_file(context_fixture_path),
        "decisions_path": str(decisions_path),
        "decisions_sha256": sha256_file(decisions_path),
        "orders_path": str(orders_path),
        "orders_sha256": sha256_file(orders_path),
        "fills_path": str(fills_path),
        "fills_sha256": sha256_file(fills_path),
        "account_snapshots_path": str(account_snapshots_path),
        "account_snapshots_sha256": sha256_file(account_snapshots_path),
        "agent_registry_path": str(agent_registry_path),
        "agent_registry_sha256": sha256_file(agent_registry_path),
        "leaderboard_path": str(leaderboard_path),
        "leaderboard_sha256": sha256_file(leaderboard_path),
        "config": cfg,
        "config_sha256": canonical_json_hash(cfg),
        "previous_round_manifest_hash": previous_round_manifest_hash,
        "round_manifest_hash": "",
        "notes": [
            "round_manifest_hash excludes generated_at and round_manifest_hash for deterministic reproducibility.",
            "This is a local proof layer for future Keeta anchoring; no blockchain write is performed.",
        ],
    }
    manifest_data["round_manifest_hash"] = build_manifest_hash(manifest_data)
    return RoundManifestV1.model_validate(manifest_data)


def render_manifest_report(manifest: RoundManifestV1) -> str:
    return "\n".join(
        [
            "# Round Manifest Report",
            "",
            f"- Generated at: `{manifest.generated_at.isoformat()}`",
            f"- Round ID: `{manifest.round_id}`",
            f"- Arena mode: `{manifest.arena_mode}`",
            "",
            "## Artifact Hashes",
            "",
            f"- Context fixture: `{manifest.context_fixture_sha256}`",
            f"- Decisions: `{manifest.decisions_sha256}`",
            f"- Orders: `{manifest.orders_sha256}`",
            f"- Fills: `{manifest.fills_sha256}`",
            f"- Account snapshots: `{manifest.account_snapshots_sha256}`",
            f"- Agent registry: `{manifest.agent_registry_sha256}`",
            f"- Leaderboard: `{manifest.leaderboard_sha256}`",
            f"- Config: `{manifest.config_sha256}`",
            "",
            "## Manifest Hash",
            "",
            f"- `round_manifest_hash`: `{manifest.round_manifest_hash}`",
            "",
            "## Determinism Note",
            "",
            "- Hash excludes `generated_at` and `round_manifest_hash` so same inputs/config produce the same manifest hash.",
            "",
            "## Scope",
            "",
            "- Local proof layer only. No blockchain anchoring in Krok 5.",
        ]
    ) + "\n"

