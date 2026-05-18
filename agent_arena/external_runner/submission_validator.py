from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from agent_arena.contracts.external_runner_v1 import (
    ExternalRunnerContext,
    ExternalRunnerSubmission,
    ExternalRunnerValidationResult,
)


def _load_context_index(contexts_dir: Path) -> dict[str, ExternalRunnerContext]:
    index: dict[str, ExternalRunnerContext] = {}
    if not contexts_dir.exists():
        return index
    for path in contexts_dir.glob("*.json"):
        try:
            data = json.loads(path.read_text())
            ctx = ExternalRunnerContext.model_validate(data)
            index[ctx.context_id] = ctx
        except Exception:
            pass
    return index


def validate_submission_file(
    path: Path,
    context_index: dict[str, ExternalRunnerContext],
) -> ExternalRunnerValidationResult:
    now = datetime.now(UTC)
    filename = path.name

    def _fail(reason: str, agent_id: str | None = None, round_id: str | None = None, context_id: str | None = None) -> ExternalRunnerValidationResult:
        return ExternalRunnerValidationResult(
            schema_version="agent_arena.external_runner_validation_result.v1",
            submission_file=filename,
            agent_id=agent_id,
            round_id=round_id,
            context_id=context_id,
            valid=False,
            rejection_reason=reason,
            validated_at=now,
        )

    # Parse raw JSON
    try:
        raw = json.loads(path.read_text())
    except Exception as exc:
        return _fail(f"malformed_json: {exc}")

    if not isinstance(raw, dict):
        return _fail("submission_must_be_json_object")

    # Validate schema
    try:
        sub = ExternalRunnerSubmission.model_validate(raw)
    except ValidationError as exc:
        return _fail(f"schema_validation_failed: {exc.error_count()} error(s) — {exc.errors()[0]['msg']}")

    # Validate context_id exists
    ctx = context_index.get(sub.context_id)
    if ctx is None:
        return _fail(
            f"unknown_context_id: {sub.context_id!r}",
            agent_id=sub.agent_id,
            round_id=sub.round_id,
            context_id=sub.context_id,
        )

    # Validate round_id matches context
    if sub.round_id != ctx.round_id:
        return _fail(
            f"round_id_mismatch: submission has {sub.round_id!r} but context has {ctx.round_id!r}",
            agent_id=sub.agent_id,
            round_id=sub.round_id,
            context_id=sub.context_id,
        )

    # Validate action is allowed
    if sub.action not in ctx.allowed_actions:
        return _fail(
            f"action_not_allowed: {sub.action!r} not in {ctx.allowed_actions}",
            agent_id=sub.agent_id,
            round_id=sub.round_id,
            context_id=sub.context_id,
        )

    return ExternalRunnerValidationResult(
        schema_version="agent_arena.external_runner_validation_result.v1",
        submission_file=filename,
        agent_id=sub.agent_id,
        round_id=sub.round_id,
        context_id=sub.context_id,
        valid=True,
        rejection_reason=None,
        validated_at=now,
    )


def validate_all_submissions(
    submissions_dir: Path,
    contexts_dir: Path,
) -> list[ExternalRunnerValidationResult]:
    context_index = _load_context_index(contexts_dir)
    results: list[ExternalRunnerValidationResult] = []
    if not submissions_dir.exists():
        return results
    for path in sorted(submissions_dir.glob("*.json")):
        result = validate_submission_file(path, context_index)
        results.append(result)
    return results
