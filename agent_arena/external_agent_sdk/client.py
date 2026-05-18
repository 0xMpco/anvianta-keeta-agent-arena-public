"""ArenaClient — SDK Mini v1 for external agents.

Local-only. No HTTP, no auth, no wallet, no network calls of any kind.
All operations read from and write to the local filesystem.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from agent_arena.contracts.external_agent_submission_package_v1 import (
    ExternalAgentManifest,
    ExternalAgentSubmissionPackagePayload,
    SubmissionPackageValidationResult,
)
from agent_arena.contracts.external_runner_v1 import ExternalRunnerContext
from agent_arena.security.agent_id import validate_agent_id


ExternalAgentAction = Literal["PREDICT_YES", "PREDICT_NO", "ABSTAIN"]

_MANIFEST_SCHEMA = "agent_arena.external_agent_manifest.v1"
_SUBMISSION_SCHEMA = "agent_arena.external_runner_submission.v1"
_CONTEXTS_MANIFEST_FILE = "external_runner_contexts_manifest.json"


class ArenaClient:
    """Thin local client for the ANVIANTA external agent protocol.

    Typical usage::

        client = ArenaClient()
        ctx = client.load_context("artifacts/external_runner/contexts/")
        submission = client.build_submission(ctx, action="PREDICT_YES", confidence=0.72)
        client.save_submission_package(submission, out_dir="my_submissions/")
    """

    # ------------------------------------------------------------------
    # Context loading
    # ------------------------------------------------------------------

    def load_context(self, contexts_dir: str | Path) -> ExternalRunnerContext:
        """Load the first context from the exported contexts directory.

        The contexts directory is produced by the arena's context exporter.
        Contexts are sorted lexicographically by filename (which encodes round
        and market order) so the first context is always deterministic.
        Use ``load_context_by_id`` for full control.
        """
        contexts_dir = Path(contexts_dir)
        ids = self.list_context_ids(contexts_dir)
        if not ids:
            raise FileNotFoundError(
                f"No context files found in {contexts_dir}. "
                "Run the arena context exporter first."
            )
        return self.load_context_by_id(contexts_dir, ids[0])

    def load_context_by_id(
        self, contexts_dir: str | Path, context_id: str
    ) -> ExternalRunnerContext:
        """Load a specific context by its context_id."""
        contexts_dir = Path(contexts_dir)
        ctx_path = contexts_dir / f"{context_id}.json"
        if not ctx_path.exists():
            raise FileNotFoundError(f"Context file not found: {ctx_path}")
        data = json.loads(ctx_path.read_text(encoding="utf-8"))
        return ExternalRunnerContext.model_validate(data)

    def list_context_ids(self, contexts_dir: str | Path) -> list[str]:
        """Return all available context IDs (sorted) from the contexts directory.

        Context files are named ``ctx_<round_id>_<market_id>.json``.  The
        context_id is derived from the filename by stripping the ``.json``
        suffix, which is stable and matches the ``context_id`` field inside
        each file.
        """
        contexts_dir = Path(contexts_dir)
        files = sorted(contexts_dir.glob("ctx_*.json"))
        return [f.stem for f in files]

    # ------------------------------------------------------------------
    # Manifest builder
    # ------------------------------------------------------------------

    def build_agent_manifest(
        self,
        *,
        agent_id: str,
        agent_name: str,
        author_name: str,
        strategy_type: str,
        version: str = "1.0.0",
        description: str = "",
        website: str | None = None,
        github: str | None = None,
        x_handle: str | None = None,
    ) -> ExternalAgentManifest:
        """Build and validate an agent manifest (identity card)."""
        return ExternalAgentManifest(
            schema_version=_MANIFEST_SCHEMA,
            agent_id=validate_agent_id(agent_id, field_name="manifest.agent_id"),
            agent_name=agent_name,
            author_name=author_name,
            strategy_type=strategy_type,
            version=version,
            description=description or f"{agent_name} by {author_name}",
            website=website,
            github=github,
            x_handle=x_handle,
        )

    # ------------------------------------------------------------------
    # Submission builder
    # ------------------------------------------------------------------

    def build_submission(
        self,
        context: ExternalRunnerContext,
        *,
        action: ExternalAgentAction,
        confidence: float,
        agent_id: str | None = None,
        reasoning_summary: str | None = None,
    ) -> ExternalAgentSubmissionPackagePayload:
        """Build and validate a submission payload for the given context.

        Args:
            context: The context downloaded from the arena.
            action: One of PREDICT_YES, PREDICT_NO, ABSTAIN.
            confidence: Float in [0.0, 1.0].
            agent_id: Agent identifier. Must match your manifest.
            reasoning_summary: Optional human-readable explanation (≤ 512 chars).
        """
        if agent_id is None:
            raise ValueError(
                "agent_id is required. It must match the agent_id in your manifest."
            )
        safe_agent_id = validate_agent_id(agent_id, field_name="submission.agent_id")
        return ExternalAgentSubmissionPackagePayload(
            schema_version=_SUBMISSION_SCHEMA,
            agent_id=safe_agent_id,
            tournament_id=context.tournament_id,
            round_id=context.round_id,
            context_id=context.context_id,
            action=action,
            confidence=confidence,
            generated_at=datetime.now(UTC),
            reasoning_summary=reasoning_summary,
        )

    # ------------------------------------------------------------------
    # Package validation
    # ------------------------------------------------------------------

    def validate_submission_package(
        self,
        manifest: ExternalAgentManifest,
        submission: ExternalAgentSubmissionPackagePayload,
    ) -> SubmissionPackageValidationResult:
        """Validate that manifest and submission are consistent.

        Checks agent_id cross-field consistency. The arena's own validator
        runs the same checks on import — this lets you catch errors locally
        before submitting.
        """
        errors: list[str] = []
        if manifest.agent_id != submission.agent_id:
            errors.append(
                f"agent_id mismatch: manifest={manifest.agent_id!r} "
                f"!= submission={submission.agent_id!r}"
            )
        if submission.confidence < 0.0 or submission.confidence > 1.0:
            errors.append(
                f"confidence out of range: {submission.confidence} (must be [0, 1])"
            )
        return SubmissionPackageValidationResult(
            schema_version="agent_arena.submission_package_validation_result.v1",
            valid=len(errors) == 0,
            agent_id=submission.agent_id,
            tournament_id=submission.tournament_id,
            context_id=submission.context_id,
            errors=errors,
        )

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save_submission_package(
        self,
        submission: ExternalAgentSubmissionPackagePayload,
        out_dir: str | Path,
        manifest: ExternalAgentManifest | None = None,
    ) -> dict[str, Path]:
        """Write submission (and optionally manifest) JSON files to out_dir.

        Returns a dict with keys ``submission`` (and ``manifest`` if provided)
        pointing to the written paths.
        """
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        submission_data = submission.model_dump(mode="json")
        safe_submission_agent_id = validate_agent_id(submission.agent_id, field_name="submission.agent_id")
        submission_path = out_dir / f"submission_{safe_submission_agent_id}.json"
        submission_path.write_text(
            json.dumps(submission_data, indent=2, default=str) + "\n",
            encoding="utf-8",
        )

        written: dict[str, Path] = {"submission": submission_path}

        if manifest is not None:
            manifest_data = manifest.model_dump(mode="json")
            safe_manifest_agent_id = validate_agent_id(manifest.agent_id, field_name="manifest.agent_id")
            manifest_path = out_dir / f"agent_manifest_{safe_manifest_agent_id}.json"
            manifest_path.write_text(
                json.dumps(manifest_data, indent=2) + "\n",
                encoding="utf-8",
            )
            written["manifest"] = manifest_path

        return written
