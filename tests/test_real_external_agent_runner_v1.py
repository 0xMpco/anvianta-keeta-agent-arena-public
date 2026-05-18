from __future__ import annotations

import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

from agent_arena.contracts.external_runner_v1 import (
    ExternalRunnerContext,
    ExternalRunnerManifest,
    ExternalRunnerSubmission,
    ExternalRunnerValidationResult,
)
from agent_arena.external_runner.context_exporter import build_all_contexts, export_contexts
from agent_arena.external_runner.submission_validator import (
    validate_all_submissions,
    validate_submission_file,
    _load_context_index,
)
from agent_arena.external_runner.runner_importer import import_submissions


# ---------------------------------------------------------------------------
# Context export
# ---------------------------------------------------------------------------


def test_build_all_contexts_deterministic():
    c1 = build_all_contexts()
    c2 = build_all_contexts()
    assert len(c1) == len(c2)
    for a, b in zip(c1, c2):
        assert a.model_dump() == b.model_dump()


def test_build_all_contexts_count():
    contexts = build_all_contexts()
    # 3 rounds × 2 markets each
    assert len(contexts) == 6


def test_build_all_contexts_schema():
    for ctx in build_all_contexts():
        assert ctx.schema_version == "agent_arena.external_runner_context.v1"
        assert ctx.allowed_actions == ["PREDICT_YES", "PREDICT_NO", "ABSTAIN"]
        assert ctx.asset in ("BTC", "ETH")
        assert ctx.timeframe == "5M"
        assert ctx.reference_price_open > 0


def test_export_contexts_writes_files():
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp) / "contexts"
        result = export_contexts(out_dir=out_dir)
        assert result["manifest"]["context_count"] == 6
        files = list(out_dir.glob("*.json"))
        assert len(files) == 6
        # Each file is valid JSON parseable as ExternalRunnerContext
        for f in files:
            data = json.loads(f.read_text())
            ctx = ExternalRunnerContext.model_validate(data)
            assert ctx.context_id


def test_export_contexts_manifest_written():
    with tempfile.TemporaryDirectory() as tmp:
        out_dir = Path(tmp) / "contexts"
        result = export_contexts(out_dir=out_dir)
        manifest = ExternalRunnerManifest.model_validate(result["manifest"])
        assert manifest.protocol_version == "v1"
        assert len(manifest.context_ids) == 6


# ---------------------------------------------------------------------------
# Submission validation
# ---------------------------------------------------------------------------


def _make_valid_submission(ctx: ExternalRunnerContext) -> dict:
    return {
        "schema_version": "agent_arena.external_runner_submission.v1",
        "agent_id": "test_agent_v1",
        "round_id": ctx.round_id,
        "context_id": ctx.context_id,
        "action": "PREDICT_YES",
        "confidence": 0.75,
        "generated_at": datetime.now(UTC).isoformat(),
        "reasoning_summary": "test",
    }


def test_valid_submission_accepted():
    contexts = build_all_contexts()
    ctx = contexts[0]
    index = {ctx.context_id: ctx}
    with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False) as f:
        json.dump(_make_valid_submission(ctx), f)
        path = Path(f.name)
    result = validate_submission_file(path, index)
    assert result.valid is True
    assert result.rejection_reason is None


def test_invalid_action_rejected():
    contexts = build_all_contexts()
    ctx = contexts[0]
    index = {ctx.context_id: ctx}
    sub = _make_valid_submission(ctx)
    sub["action"] = "BUY"
    with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False) as f:
        json.dump(sub, f)
        path = Path(f.name)
    result = validate_submission_file(path, index)
    assert result.valid is False


def test_wrong_round_id_rejected():
    contexts = build_all_contexts()
    ctx = contexts[0]
    index = {ctx.context_id: ctx}
    sub = _make_valid_submission(ctx)
    sub["round_id"] = "wrong_round"
    with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False) as f:
        json.dump(sub, f)
        path = Path(f.name)
    result = validate_submission_file(path, index)
    assert result.valid is False
    assert "round_id_mismatch" in (result.rejection_reason or "")


def test_unknown_context_id_rejected():
    contexts = build_all_contexts()
    ctx = contexts[0]
    index = {ctx.context_id: ctx}
    sub = _make_valid_submission(ctx)
    sub["context_id"] = "ctx_does_not_exist"
    with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False) as f:
        json.dump(sub, f)
        path = Path(f.name)
    result = validate_submission_file(path, index)
    assert result.valid is False
    assert "unknown_context_id" in (result.rejection_reason or "")


def test_missing_required_field_rejected():
    contexts = build_all_contexts()
    ctx = contexts[0]
    index = {ctx.context_id: ctx}
    sub = _make_valid_submission(ctx)
    del sub["agent_id"]
    with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False) as f:
        json.dump(sub, f)
        path = Path(f.name)
    result = validate_submission_file(path, index)
    assert result.valid is False


def test_invalid_confidence_rejected():
    contexts = build_all_contexts()
    ctx = contexts[0]
    index = {ctx.context_id: ctx}
    sub = _make_valid_submission(ctx)
    sub["confidence"] = 1.5  # > 1.0
    with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False) as f:
        json.dump(sub, f)
        path = Path(f.name)
    result = validate_submission_file(path, index)
    assert result.valid is False


def test_malformed_json_rejected():
    with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False) as f:
        f.write("{ not valid json }")
        path = Path(f.name)
    result = validate_submission_file(path, {})
    assert result.valid is False
    assert "malformed_json" in (result.rejection_reason or "")


def test_extra_fields_rejected():
    contexts = build_all_contexts()
    ctx = contexts[0]
    index = {ctx.context_id: ctx}
    sub = _make_valid_submission(ctx)
    sub["secret_field"] = "injected"
    with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False) as f:
        json.dump(sub, f)
        path = Path(f.name)
    result = validate_submission_file(path, index)
    assert result.valid is False


# ---------------------------------------------------------------------------
# Import and scoring
# ---------------------------------------------------------------------------


def test_import_empty_submissions_dir():
    with tempfile.TemporaryDirectory() as tmp:
        subs_dir = Path(tmp) / "submissions"
        ctx_dir = Path(tmp) / "contexts"
        results_dir = Path(tmp) / "results"
        public_dir = Path(tmp) / "public"
        subs_dir.mkdir()
        ctx_dir.mkdir()
        result = import_submissions(
            submissions_dir=subs_dir,
            contexts_dir=ctx_dir,
            results_dir=results_dir,
            public_dir=public_dir,
        )
        assert result["import_result"]["total_submissions"] == 0
        assert result["leaderboard"] == []


def test_import_valid_submissions_scores_correctly():
    contexts = build_all_contexts()

    with tempfile.TemporaryDirectory() as tmp:
        ctx_dir = Path(tmp) / "contexts"
        subs_dir = Path(tmp) / "submissions"
        results_dir = Path(tmp) / "results"
        public_dir = Path(tmp) / "public"
        ctx_dir.mkdir()
        subs_dir.mkdir()

        # Write contexts
        for ctx in contexts:
            (ctx_dir / f"{ctx.context_id}.json").write_text(
                json.dumps(ctx.model_dump(mode="json"), indent=2)
            )

        # Write one agent with all YES submissions
        for ctx in contexts:
            sub = {
                "schema_version": "agent_arena.external_runner_submission.v1",
                "agent_id": "test_yes_agent",
                "round_id": ctx.round_id,
                "context_id": ctx.context_id,
                "action": "PREDICT_YES",
                "confidence": 0.8,
                "generated_at": datetime.now(UTC).isoformat(),
            }
            (subs_dir / f"test_yes_agent__{ctx.context_id}.json").write_text(json.dumps(sub))

        result = import_submissions(
            submissions_dir=subs_dir,
            contexts_dir=ctx_dir,
            results_dir=results_dir,
            public_dir=public_dir,
        )

        assert result["import_result"]["valid_count"] == 6
        assert result["import_result"]["rejected_count"] == 0
        assert len(result["leaderboard"]) == 1
        entry = result["leaderboard"][0]
        assert entry["agent_id"] == "test_yes_agent"
        assert entry["participation_count"] == 6


def test_leaderboard_determinism():
    """Same inputs produce identical leaderboard hash."""
    contexts = build_all_contexts()

    def _run_once(tmp_root: str) -> str:
        root = Path(tmp_root)
        ctx_dir = root / "contexts"
        subs_dir = root / "submissions"
        ctx_dir.mkdir()
        subs_dir.mkdir()
        for ctx in contexts:
            (ctx_dir / f"{ctx.context_id}.json").write_text(
                json.dumps(ctx.model_dump(mode="json"), indent=2)
            )
            sub = {
                "schema_version": "agent_arena.external_runner_submission.v1",
                "agent_id": "agent_a",
                "round_id": ctx.round_id,
                "context_id": ctx.context_id,
                "action": "PREDICT_YES",
                "confidence": 0.6,
                "generated_at": "2026-05-11T09:00:00+00:00",
            }
            (subs_dir / f"agent_a__{ctx.context_id}.json").write_text(json.dumps(sub))
        result = import_submissions(
            submissions_dir=subs_dir,
            contexts_dir=ctx_dir,
            results_dir=root / "results",
            public_dir=root / "public",
        )
        return result["tournament_results"]["leaderboard_hash"]

    with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
        h1 = _run_once(t1)
        h2 = _run_once(t2)
        assert h1 == h2, f"Leaderboard hash not deterministic: {h1} != {h2}"


def test_multi_agent_scoring_consistency():
    contexts = build_all_contexts()
    with tempfile.TemporaryDirectory() as tmp:
        ctx_dir = Path(tmp) / "contexts"
        subs_dir = Path(tmp) / "submissions"
        ctx_dir.mkdir()
        subs_dir.mkdir()

        for ctx in contexts:
            (ctx_dir / f"{ctx.context_id}.json").write_text(
                json.dumps(ctx.model_dump(mode="json"), indent=2)
            )

        for agent_id, action in [("agent_yes", "PREDICT_YES"), ("agent_no", "PREDICT_NO"), ("agent_abstain", "ABSTAIN")]:
            for ctx in contexts:
                sub = {
                    "schema_version": "agent_arena.external_runner_submission.v1",
                    "agent_id": agent_id,
                    "round_id": ctx.round_id,
                    "context_id": ctx.context_id,
                    "action": action,
                    "confidence": 0.5,
                    "generated_at": "2026-05-11T09:00:00+00:00",
                }
                (subs_dir / f"{agent_id}__{ctx.context_id}.json").write_text(json.dumps(sub))

        result = import_submissions(
            submissions_dir=subs_dir,
            contexts_dir=ctx_dir,
            results_dir=Path(tmp) / "results",
            public_dir=Path(tmp) / "public",
        )

        lb = result["leaderboard"]
        assert len(lb) == 3

        # ABSTAIN agent has zero cumulative score and zero participation
        abstain_entry = next(e for e in lb if e["agent_id"] == "agent_abstain")
        assert abstain_entry["cumulative_score"] == 0.0
        assert abstain_entry["participation_count"] == 0
        assert abstain_entry["abstain_count"] == 6


def test_no_network_calls():
    """Importing and exporting must not require network — if code runs it passes."""
    import socket
    original_create = socket.socket

    call_count = 0

    class _NoNetwork:
        def __init__(self, *a, **kw):
            nonlocal call_count
            call_count += 1
            raise OSError("Network access is forbidden in external runner")

    socket.socket = _NoNetwork  # type: ignore[assignment]
    try:
        contexts = build_all_contexts()
        assert len(contexts) == 6
    finally:
        socket.socket = original_create

    assert call_count == 0, f"Network was accessed {call_count} times"
