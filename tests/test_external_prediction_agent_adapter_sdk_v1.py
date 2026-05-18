from __future__ import annotations

import ast
import importlib
import json
import socket
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.external_prediction_agent_adapter_v1 import (
    ExternalPredictionAgentContext,
    ExternalPredictionAgentMetadata,
    ExternalPredictionAgentResult,
)
from agent_arena.prediction_market.external_agent_sdk import (
    build_external_prediction_agent_registry,
    run_external_prediction_agent_demo,
    validate_external_prediction_adapter,
)


ARTIFACT_ROOT = Path("/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/external_agents")
DEMO_RESULTS = ARTIFACT_ROOT / "external_agent_demo_results.json"
REGISTRY = ARTIFACT_ROOT / "external_agent_registry.json"
VALIDATION = ARTIFACT_ROOT / "external_agent_validation.json"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _load(path: Path):
    return json.loads(_read(path))


def _sample_context() -> ExternalPredictionAgentContext:
    return ExternalPredictionAgentContext(
        context_id="round_001:R1_BTC_UP_5M",
        tournament_id="pred_tournament_v1",
        season_id="season_demo_2026_s1",
        round_id="round_001",
        round_number=1,
        market_id="R1_BTC_UP_5M",
        market_question="Will R1_BTC_UP_5M resolve YES?",
        deterministic_decision_time=datetime(2026, 5, 11, 9, 1, tzinfo=UTC),
    )


def test_adapter_contract_validation() -> None:
    payload = run_external_prediction_agent_demo()
    first = payload["results"]["results"][0]
    ExternalPredictionAgentResult.model_validate(first)


def test_deterministic_adapter_execution() -> None:
    run_external_prediction_agent_demo()
    a = {
        "demo": _read(DEMO_RESULTS),
        "registry": _read(REGISTRY),
        "validation": _read(VALIDATION),
    }
    run_external_prediction_agent_demo()
    b = {
        "demo": _read(DEMO_RESULTS),
        "registry": _read(REGISTRY),
        "validation": _read(VALIDATION),
    }
    assert a == b


def test_adapter_registry_generation() -> None:
    run_external_prediction_agent_demo()
    assert REGISTRY.exists()
    payload = _load(REGISTRY)
    assert payload["adapter_count"] == 3


def test_invalid_adapter_fails_clearly() -> None:
    class InvalidMetadataAdapter:
        def get_agent_metadata(self) -> ExternalPredictionAgentMetadata:
            return ExternalPredictionAgentMetadata(
                adapter_id="bad_adapter",
                agent_id="bad_agent",
                display_name="Bad",
                adapter_version="v1",
                deterministic_local_only=False,
                stateless_interface=True,
                network_access_required=False,
                description="invalid deterministic flag",
            )

        def predict(self, context: ExternalPredictionAgentContext):
            raise AssertionError("not expected")

    try:
        validate_external_prediction_adapter(InvalidMetadataAdapter(), [_sample_context()])
        raise AssertionError("expected invalid adapter metadata failure")
    except ValueError as exc:
        assert "deterministic_local_only" in str(exc)


def test_confidence_bounds_enforced() -> None:
    class BadConfidenceAdapter:
        def get_agent_metadata(self) -> ExternalPredictionAgentMetadata:
            return ExternalPredictionAgentMetadata(
                adapter_id="bad_confidence_adapter",
                agent_id="bad_confidence_agent",
                display_name="Bad Confidence",
                adapter_version="v1",
                deterministic_local_only=True,
                stateless_interface=True,
                network_access_required=False,
                description="returns confidence > 1",
            )

        def predict(self, context: ExternalPredictionAgentContext):
            return {
                "schema_version": "agent_arena.external_prediction_agent_result.v1",
                "adapter_id": "bad_confidence_adapter",
                "agent_id": "bad_confidence_agent",
                "context_id": context.context_id,
                "decision": {
                    "schema_version": "agent_arena.external_prediction_agent_decision.v1",
                    "prediction": "PREDICT_YES",
                    "confidence": 1.2,
                    "reasoning_summary": "bad",
                },
                "predicted_at": context.deterministic_decision_time,
                "deterministic_timestamp": True,
            }

    try:
        validate_external_prediction_adapter(BadConfidenceAdapter(), [_sample_context()])
        raise AssertionError("expected confidence validation failure")
    except Exception as exc:  # pydantic validation error from model validation
        assert "confidence" in str(exc).lower()


def test_unsupported_prediction_rejected() -> None:
    class BadPredictionAdapter:
        def get_agent_metadata(self) -> ExternalPredictionAgentMetadata:
            return ExternalPredictionAgentMetadata(
                adapter_id="bad_prediction_adapter",
                agent_id="bad_prediction_agent",
                display_name="Bad Prediction",
                adapter_version="v1",
                deterministic_local_only=True,
                stateless_interface=True,
                network_access_required=False,
                description="returns unsupported prediction",
            )

        def predict(self, context: ExternalPredictionAgentContext):
            return {
                "schema_version": "agent_arena.external_prediction_agent_result.v1",
                "adapter_id": "bad_prediction_adapter",
                "agent_id": "bad_prediction_agent",
                "context_id": context.context_id,
                "decision": {
                    "schema_version": "agent_arena.external_prediction_agent_decision.v1",
                    "prediction": "MAYBE",
                    "confidence": 0.5,
                    "reasoning_summary": "bad",
                },
                "predicted_at": context.deterministic_decision_time,
                "deterministic_timestamp": True,
            }

    try:
        validate_external_prediction_adapter(BadPredictionAdapter(), [_sample_context()])
        raise AssertionError("expected unsupported prediction failure")
    except Exception as exc:
        assert "prediction" in str(exc).lower()


def test_no_network_calls(monkeypatch) -> None:
    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in external adapter sdk")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = run_external_prediction_agent_demo()
    assert payload["results"]["summary"]["deterministic"] is True


def test_no_keeta_imports_calls() -> None:
    targets = [
        Path("agent_arena/prediction_market/external_agent_sdk.py"),
        Path("scripts/run_external_prediction_agent_demo.py"),
    ]
    imports = []
    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            if isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
    assert not any("keeta" in name.lower() for name in imports)

    import agent_arena.prediction_market.external_agent_sdk as mod

    reloaded = importlib.reload(mod)
    assert callable(reloaded.run_external_prediction_agent_demo)


def test_no_filesystem_mutation_outside_artifacts() -> None:
    class BadFsAdapter:
        def get_agent_metadata(self) -> ExternalPredictionAgentMetadata:
            return ExternalPredictionAgentMetadata(
                adapter_id="bad_fs_adapter",
                agent_id="bad_fs_agent",
                display_name="Bad FS",
                adapter_version="v1",
                deterministic_local_only=True,
                stateless_interface=True,
                network_access_required=False,
                description="tries to mutate docs",
            )

        def predict(self, context: ExternalPredictionAgentContext):
            Path("/Users/mapco/ai-lab/agent_arena/docs/_bad_fs_write.txt").write_text("forbidden", encoding="utf-8")
            raise AssertionError("not expected")

    try:
        validate_external_prediction_adapter(BadFsAdapter(), [_sample_context()])
        raise AssertionError("expected filesystem scope failure")
    except PermissionError as exc:
        assert "outside artifacts" in str(exc)


def test_registry_contains_expected_adapters() -> None:
    registry = build_external_prediction_agent_registry()
    ids = [adapter.get_agent_metadata().adapter_id for adapter in registry]
    assert ids == [
        "external_random_agent_adapter",
        "external_momentum_agent_adapter",
        "external_contrarian_agent_adapter",
    ]
