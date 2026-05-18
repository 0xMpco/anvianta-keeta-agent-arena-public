from __future__ import annotations

import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

from agent_arena.contracts.external_runner_v1 import ExternalAgentProfile
from agent_arena.external_runner.context_exporter import build_all_contexts
from agent_arena.external_runner.runner_importer import import_submissions, _write_public_artifacts


def _setup_full_run(tmp: str) -> dict:
    root = Path(tmp)
    ctx_dir = root / "contexts"
    subs_dir = root / "submissions"
    ctx_dir.mkdir()
    subs_dir.mkdir()

    contexts = build_all_contexts()
    for ctx in contexts:
        (ctx_dir / f"{ctx.context_id}.json").write_text(
            json.dumps(ctx.model_dump(mode="json"), indent=2)
        )

    for agent_id, action in [("agent_alpha", "PREDICT_YES"), ("agent_beta", "PREDICT_NO")]:
        for ctx in contexts:
            sub = {
                "schema_version": "agent_arena.external_runner_submission.v1",
                "agent_id": agent_id,
                "round_id": ctx.round_id,
                "context_id": ctx.context_id,
                "action": action,
                "confidence": 0.7,
                "generated_at": "2026-05-11T09:00:00+00:00",
            }
            (subs_dir / f"{agent_id}__{ctx.context_id}.json").write_text(json.dumps(sub))

    profiles = [
        ExternalAgentProfile(
            agent_id="agent_alpha",
            agent_name="Alpha Agent",
            author_name="Alice",
            strategy_type="always_yes",
            version="v1",
            description="Always votes YES.",
            registered_at=datetime(2026, 5, 11, tzinfo=UTC),
        ),
        ExternalAgentProfile(
            agent_id="agent_beta",
            agent_name="Beta Agent",
            author_name="Bob",
            strategy_type="always_no",
            version="v1",
            description="Always votes NO.",
            registered_at=datetime(2026, 5, 11, tzinfo=UTC),
        ),
    ]

    return import_submissions(
        submissions_dir=subs_dir,
        contexts_dir=ctx_dir,
        results_dir=root / "results",
        public_dir=root / "public",
        agent_profiles=profiles,
    )


def test_public_leaderboard_written():
    with tempfile.TemporaryDirectory() as tmp:
        result = _setup_full_run(tmp)
        public_lb = json.loads((Path(tmp) / "public" / "public_leaderboard.json").read_text())
        assert len(public_lb) == 2
        assert public_lb[0]["rank"] == 1


def test_public_leaderboard_no_internal_paths():
    with tempfile.TemporaryDirectory() as tmp:
        result = _setup_full_run(tmp)
        raw = (Path(tmp) / "public" / "public_leaderboard.json").read_text()
        assert "/Users/" not in raw
        assert tmp not in raw


def test_public_agent_profiles_written():
    with tempfile.TemporaryDirectory() as tmp:
        result = _setup_full_run(tmp)
        profiles = json.loads((Path(tmp) / "public" / "public_agent_profiles.json").read_text())
        agent_ids = {p["agent_id"] for p in profiles}
        assert "agent_alpha" in agent_ids
        assert "agent_beta" in agent_ids


def test_public_competition_summary_written():
    with tempfile.TemporaryDirectory() as tmp:
        result = _setup_full_run(tmp)
        summary = json.loads((Path(tmp) / "public" / "public_competition_summary.json").read_text())
        assert summary["agent_count"] == 2
        assert "leaderboard_hash" in summary
        assert summary["leaderboard_hash"].startswith("sha256:")


def test_public_competition_card_written():
    with tempfile.TemporaryDirectory() as tmp:
        result = _setup_full_run(tmp)
        card = (Path(tmp) / "public" / "public_competition_card.md").read_text()
        assert "ANVIANTA" in card
        assert "Leaderboard" in card
        assert "sha256:" in card


def test_no_secrets_in_public_artifacts():
    with tempfile.TemporaryDirectory() as tmp:
        result = _setup_full_run(tmp)
        public_dir = Path(tmp) / "public"
        for f in public_dir.iterdir():
            content = f.read_text()
            assert "/Users/" not in content
            assert tmp not in content
            assert "SECRET" not in content.upper() or "secret_field" not in content


def test_proof_hash_deterministic():
    with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
        r1 = _setup_full_run(t1)
        r2 = _setup_full_run(t2)
        h1 = r1["tournament_results"]["leaderboard_hash"]
        h2 = r2["tournament_results"]["leaderboard_hash"]
        assert h1 == h2, f"Proof hash not deterministic: {h1!r} != {h2!r}"


def test_no_keeta_dependency():
    """Public export should not import any keeta modules."""
    import sys
    from agent_arena.external_runner import runner_importer
    module_names = set(sys.modules.keys())
    keeta_modules = [m for m in module_names if "keeta" in m.lower()]
    # keeta modules may be loaded elsewhere but runner_importer itself must not
    src = Path(runner_importer.__file__).read_text()
    assert "keeta" not in src.lower()


def test_no_live_trading_dependency():
    import sys
    from agent_arena.external_runner import runner_importer
    src = Path(runner_importer.__file__).read_text()
    for forbidden in ("binance", "bybit", "exchange", "wallet", "staking"):
        assert forbidden not in src.lower(), f"Forbidden term in runner_importer: {forbidden}"
