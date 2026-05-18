from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from agent_arena.contracts.external_runner_v1 import (
    ExternalRunnerContext,
    ExternalRunnerManifest,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash


ROOT = Path(__file__).resolve().parents[2]
CONTEXTS_DIR = ROOT / "artifacts" / "external_runner" / "contexts"
MANIFEST_PATH = ROOT / "artifacts" / "external_runner" / "external_runner_manifest.json"

_TOURNAMENT_ID = "ext_runner_tournament_001"
_SEASON_ID = "season_001"

# Deterministic base time
_BASE_TIME = datetime(2026, 5, 11, 9, 0, 0, tzinfo=UTC)

_ROUND_DEFINITIONS = [
    {
        "round_id": "ext_round_001",
        "round_number": 1,
        "markets": [
            {
                "market_id": "BTC_UP_5M_R1",
                "question": "Will BTC price be higher in 5 minutes?",
                "asset": "BTC",
                "reference_price_open": 100_000.0,
            },
            {
                "market_id": "ETH_UP_5M_R1",
                "question": "Will ETH price be higher in 5 minutes?",
                "asset": "ETH",
                "reference_price_open": 5_000.0,
            },
        ],
    },
    {
        "round_id": "ext_round_002",
        "round_number": 2,
        "markets": [
            {
                "market_id": "BTC_UP_5M_R2",
                "question": "Will BTC price be higher in 5 minutes?",
                "asset": "BTC",
                "reference_price_open": 100_200.0,
            },
            {
                "market_id": "ETH_UP_5M_R2",
                "question": "Will ETH price be higher in 5 minutes?",
                "asset": "ETH",
                "reference_price_open": 5_050.0,
            },
        ],
    },
    {
        "round_id": "ext_round_003",
        "round_number": 3,
        "markets": [
            {
                "market_id": "BTC_UP_5M_R3",
                "question": "Will BTC price be higher in 5 minutes?",
                "asset": "BTC",
                "reference_price_open": 99_800.0,
            },
            {
                "market_id": "ETH_UP_5M_R3",
                "question": "Will ETH price be higher in 5 minutes?",
                "asset": "ETH",
                "reference_price_open": 4_980.0,
            },
        ],
    },
]


def _context_id(round_id: str, market_id: str) -> str:
    return f"ctx_{round_id}_{market_id}"


def build_all_contexts() -> list[ExternalRunnerContext]:
    contexts: list[ExternalRunnerContext] = []
    for round_def in _ROUND_DEFINITIONS:
        round_offset = (round_def["round_number"] - 1) * 5
        decision_deadline = _BASE_TIME + timedelta(minutes=round_offset + 4)
        for market in round_def["markets"]:
            ctx = ExternalRunnerContext(
                context_id=_context_id(round_def["round_id"], market["market_id"]),
                tournament_id=_TOURNAMENT_ID,
                season_id=_SEASON_ID,
                round_id=round_def["round_id"],
                round_number=round_def["round_number"],
                market_id=market["market_id"],
                market_question=market["question"],
                asset=market["asset"],
                timeframe="5M",
                reference_price_open=market["reference_price_open"],
                decision_deadline=decision_deadline,
                allowed_actions=["PREDICT_YES", "PREDICT_NO", "ABSTAIN"],
            )
            contexts.append(ctx)
    return contexts


def export_contexts(out_dir: Path | None = None) -> dict:
    out_dir = out_dir or CONTEXTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    contexts = build_all_contexts()
    context_ids: list[str] = []
    context_files: list[str] = []

    for ctx in contexts:
        filename = f"{ctx.context_id}.json"
        path = out_dir / filename
        path.write_text(json.dumps(ctx.model_dump(mode="json"), indent=2))
        context_ids.append(ctx.context_id)
        context_files.append(str(path))

    manifest_id = canonical_json_hash({"context_ids": context_ids, "tournament_id": _TOURNAMENT_ID})
    manifest = ExternalRunnerManifest(
        manifest_id=manifest_id,
        tournament_id=_TOURNAMENT_ID,
        season_id=_SEASON_ID,
        exported_at=datetime.now(UTC),
        context_count=len(contexts),
        context_ids=context_ids,
        context_files=context_files,
        notes=(
            "File-based external runner protocol v1. "
            "Read context files, write submissions to artifacts/external_runner/submissions/. "
            "See docs/ANVIANTA_EXTERNAL_AGENT_PROTOCOL_V1.md for full spec."
        ),
    )

    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2))

    return {
        "contexts": [c.model_dump(mode="json") for c in contexts],
        "manifest": manifest.model_dump(mode="json"),
        "paths": {
            "contexts_dir": str(out_dir),
            "manifest_path": str(MANIFEST_PATH),
        },
    }
