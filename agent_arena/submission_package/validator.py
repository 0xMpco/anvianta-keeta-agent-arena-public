from __future__ import annotations

"""Deterministic validator for the v1 external agent submission package."""

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from agent_arena.contracts.external_agent_submission_package_v1 import (
    ExternalAgentManifest,
    ExternalAgentSubmissionPackagePayload,
    SubmissionPackageValidationResult,
)


ALLOWED_ACTIONS = {"PREDICT_YES", "PREDICT_NO", "ABSTAIN"}


def _load_json(path: Path) -> tuple[Any | None, str | None]:
    try:
        return json.loads(path.read_text()), None
    except FileNotFoundError:
        return None, f"file_not_found: {path}"
    except json.JSONDecodeError as exc:
        return None, f"malformed_json: {exc}"


def validate_submission_package(
    manifest_path: Path,
    submission_path: Path,
) -> SubmissionPackageValidationResult:
    """Validate a (manifest, submission) pair locally.

    Returns a SubmissionPackageValidationResult — never raises on user input.
    """
    errors: list[str] = []

    manifest_data, m_err = _load_json(manifest_path)
    submission_data, s_err = _load_json(submission_path)

    if m_err:
        errors.append(f"manifest:{m_err}")
    if s_err:
        errors.append(f"submission:{s_err}")

    manifest: ExternalAgentManifest | None = None
    submission: ExternalAgentSubmissionPackagePayload | None = None

    if manifest_data is not None:
        if not isinstance(manifest_data, dict):
            errors.append("manifest:must_be_json_object")
        else:
            try:
                manifest = ExternalAgentManifest.model_validate(manifest_data)
            except ValidationError as exc:
                for err in exc.errors():
                    loc = ".".join(str(x) for x in err["loc"])
                    errors.append(f"manifest:{loc}:{err['msg']}")

    if submission_data is not None:
        if not isinstance(submission_data, dict):
            errors.append("submission:must_be_json_object")
        else:
            try:
                submission = ExternalAgentSubmissionPackagePayload.model_validate(
                    submission_data
                )
            except ValidationError as exc:
                for err in exc.errors():
                    loc = ".".join(str(x) for x in err["loc"])
                    errors.append(f"submission:{loc}:{err['msg']}")

    # Cross-field checks (only if both parsed)
    if manifest is not None and submission is not None:
        if manifest.agent_id != submission.agent_id:
            errors.append(
                f"agent_id_mismatch:manifest={manifest.agent_id!r} submission={submission.agent_id!r}"
            )
        if submission.action not in ALLOWED_ACTIONS:
            errors.append(f"action_not_allowed:{submission.action!r}")

    return SubmissionPackageValidationResult(
        valid=len(errors) == 0,
        agent_id=manifest.agent_id if manifest else (submission.agent_id if submission else None),
        tournament_id=submission.tournament_id if submission else None,
        context_id=submission.context_id if submission else None,
        errors=errors,
    )
