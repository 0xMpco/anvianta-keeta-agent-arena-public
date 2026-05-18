"""Tests for External Agent SDK Mini v1 (Krok 102)."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from agent_arena.contracts.external_runner_v1 import ExternalRunnerContext
from agent_arena.external_agent_sdk import ArenaClient

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTEXTS_DIR = REPO_ROOT / "artifacts" / "external_runner" / "contexts"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def client() -> ArenaClient:
    return ArenaClient()


@pytest.fixture()
def manifest(client: ArenaClient):
    return client.build_agent_manifest(
        agent_id="test_sdk_agent_v1",
        agent_name="Test SDK Agent",
        author_name="Test Author",
        strategy_type="test_strategy",
        version="1.0.0",
        description="An agent built for SDK tests.",
    )


@pytest.fixture()
def context(client: ArenaClient) -> ExternalRunnerContext:
    return client.load_context(CONTEXTS_DIR)


@pytest.fixture()
def submission(client: ArenaClient, context: ExternalRunnerContext):
    return client.build_submission(
        context,
        action="PREDICT_YES",
        confidence=0.72,
        agent_id="test_sdk_agent_v1",
        reasoning_summary="Test reasoning.",
    )


# ---------------------------------------------------------------------------
# load_context
# ---------------------------------------------------------------------------


class TestLoadContext:
    def test_loads_from_contexts_dir(self, client: ArenaClient):
        ctx = client.load_context(CONTEXTS_DIR)
        assert isinstance(ctx, ExternalRunnerContext)
        assert ctx.context_id
        assert ctx.asset in ("BTC", "ETH")
        assert ctx.allowed_actions

    def test_raises_if_no_context_files(self, client: ArenaClient, tmp_path: Path):
        with pytest.raises(FileNotFoundError, match="No context files found"):
            client.load_context(tmp_path)

    def test_load_context_by_id(self, client: ArenaClient):
        ids = client.list_context_ids(CONTEXTS_DIR)
        assert len(ids) > 0
        ctx = client.load_context_by_id(CONTEXTS_DIR, ids[0])
        assert ctx.context_id == ids[0]

    def test_load_context_by_id_not_found(self, client: ArenaClient):
        with pytest.raises(FileNotFoundError):
            client.load_context_by_id(CONTEXTS_DIR, "nonexistent_context_id")

    def test_list_context_ids_nonempty(self, client: ArenaClient):
        ids = client.list_context_ids(CONTEXTS_DIR)
        assert len(ids) >= 6  # 3 rounds × 2 markets

    def test_list_context_ids_empty_for_missing_dir(self, client: ArenaClient, tmp_path: Path):
        ids = client.list_context_ids(tmp_path)
        assert ids == []


# ---------------------------------------------------------------------------
# build_agent_manifest
# ---------------------------------------------------------------------------


class TestBuildAgentManifest:
    def test_builds_valid_manifest(self, manifest):
        assert manifest.agent_id == "test_sdk_agent_v1"
        assert manifest.agent_name == "Test SDK Agent"
        assert manifest.strategy_type == "test_strategy"

    def test_schema_version(self, manifest):
        assert manifest.schema_version == "agent_arena.external_agent_manifest.v1"

    def test_optional_fields_none(self, client: ArenaClient):
        m = client.build_agent_manifest(
            agent_id="min_agent_v1",
            agent_name="Min Agent",
            author_name="Author",
            strategy_type="basic",
        )
        assert m.website is None
        assert m.github is None
        assert m.x_handle is None

    def test_with_optional_fields(self, client: ArenaClient):
        m = client.build_agent_manifest(
            agent_id="full_agent_v1",
            agent_name="Full Agent",
            author_name="Author",
            strategy_type="full",
            website="https://example.com",
            github="https://github.com/ex/agent",
            x_handle="@exagent",
        )
        assert m.website == "https://example.com"
        assert m.x_handle == "@exagent"


# ---------------------------------------------------------------------------
# build_submission
# ---------------------------------------------------------------------------


class TestBuildSubmission:
    def test_builds_valid_submission(self, submission, context: ExternalRunnerContext):
        assert submission.agent_id == "test_sdk_agent_v1"
        assert submission.action == "PREDICT_YES"
        assert submission.confidence == 0.72
        assert submission.context_id == context.context_id
        assert submission.round_id == context.round_id
        assert submission.tournament_id == context.tournament_id

    def test_schema_version(self, submission):
        assert submission.schema_version == "agent_arena.external_runner_submission.v1"

    def test_all_actions(self, client: ArenaClient, context: ExternalRunnerContext):
        for action in ("PREDICT_YES", "PREDICT_NO", "ABSTAIN"):
            s = client.build_submission(
                context, action=action, confidence=0.5, agent_id="agent_x"
            )
            assert s.action == action

    def test_requires_agent_id(self, client: ArenaClient, context: ExternalRunnerContext):
        with pytest.raises(ValueError, match="agent_id is required"):
            client.build_submission(context, action="PREDICT_YES", confidence=0.5)

    def test_confidence_edge_values(self, client: ArenaClient, context: ExternalRunnerContext):
        s0 = client.build_submission(
            context, action="ABSTAIN", confidence=0.0, agent_id="agent_a"
        )
        s1 = client.build_submission(
            context, action="ABSTAIN", confidence=1.0, agent_id="agent_a"
        )
        assert s0.confidence == 0.0
        assert s1.confidence == 1.0

    def test_reasoning_summary_optional(self, client: ArenaClient, context: ExternalRunnerContext):
        s = client.build_submission(
            context, action="PREDICT_NO", confidence=0.4, agent_id="agent_a"
        )
        assert s.reasoning_summary is None


# ---------------------------------------------------------------------------
# validate_submission_package
# ---------------------------------------------------------------------------


class TestValidateSubmissionPackage:
    def test_valid_package(self, client: ArenaClient, manifest, submission):
        result = client.validate_submission_package(manifest, submission)
        assert result.valid is True
        assert result.errors == []

    def test_agent_id_mismatch(self, client: ArenaClient, manifest, context: ExternalRunnerContext):
        bad_submission = client.build_submission(
            context, action="PREDICT_YES", confidence=0.5, agent_id="wrong_agent_id"
        )
        result = client.validate_submission_package(manifest, bad_submission)
        assert result.valid is False
        assert any("agent_id mismatch" in e for e in result.errors)

    def test_returns_schema_version(self, client: ArenaClient, manifest, submission):
        result = client.validate_submission_package(manifest, submission)
        assert result.schema_version == "agent_arena.submission_package_validation_result.v1"


# ---------------------------------------------------------------------------
# save_submission_package
# ---------------------------------------------------------------------------


class TestSaveSubmissionPackage:
    def test_writes_submission_file(self, client: ArenaClient, submission, tmp_path: Path):
        written = client.save_submission_package(submission, out_dir=tmp_path)
        assert "submission" in written
        assert written["submission"].exists()

    def test_submission_json_is_valid(self, client: ArenaClient, submission, tmp_path: Path):
        written = client.save_submission_package(submission, out_dir=tmp_path)
        data = json.loads(written["submission"].read_text())
        assert data["agent_id"] == submission.agent_id
        assert data["action"] == submission.action

    def test_writes_manifest_when_provided(self, client: ArenaClient, manifest, submission, tmp_path: Path):
        written = client.save_submission_package(submission, out_dir=tmp_path, manifest=manifest)
        assert "manifest" in written
        assert written["manifest"].exists()
        data = json.loads(written["manifest"].read_text())
        assert data["agent_id"] == manifest.agent_id

    def test_no_manifest_key_when_omitted(self, client: ArenaClient, submission, tmp_path: Path):
        written = client.save_submission_package(submission, out_dir=tmp_path)
        assert "manifest" not in written

    def test_creates_out_dir(self, client: ArenaClient, submission, tmp_path: Path):
        nested = tmp_path / "deep" / "nested" / "dir"
        written = client.save_submission_package(submission, out_dir=nested)
        assert nested.exists()
        assert written["submission"].exists()


# ---------------------------------------------------------------------------
# Integration: full flow
# ---------------------------------------------------------------------------


class TestFullFlow:
    def test_build_validate_save_round_trip(self, client: ArenaClient, tmp_path: Path):
        manifest = client.build_agent_manifest(
            agent_id="round_trip_agent_v1",
            agent_name="Round Trip Agent",
            author_name="Test",
            strategy_type="integration",
        )
        ctx = client.load_context(CONTEXTS_DIR)
        submission = client.build_submission(
            ctx,
            action="PREDICT_NO",
            confidence=0.55,
            agent_id=manifest.agent_id,
            reasoning_summary="Integration test.",
        )
        validation = client.validate_submission_package(manifest, submission)
        assert validation.valid

        written = client.save_submission_package(submission, tmp_path, manifest=manifest)
        sub_data = json.loads(written["submission"].read_text())
        man_data = json.loads(written["manifest"].read_text())
        assert sub_data["agent_id"] == man_data["agent_id"]
        assert sub_data["context_id"] == ctx.context_id
