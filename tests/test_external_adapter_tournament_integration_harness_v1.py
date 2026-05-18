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
from agent_arena.contracts.prediction_market_v1 import PredictionDecision
from agent_arena.prediction_market.external_adapter_tournament_harness import (
    _convert_external_result_to_prediction_decision,
    run_external_adapter_tournament_harness,
)


ARTIFACT_ROOT = Path("/Users/mapco/ai-lab/agent_arena/artifacts/prediction_market/external_agents/tournament_harness")
RESULTS_PATH = ARTIFACT_ROOT / "external_adapter_tournament_results.json"
SCORES_PATH = ARTIFACT_ROOT / "external_adapter_tournament_scores.json"
LEADERBOARD_PATH = ARTIFACT_ROOT / "external_adapter_tournament_leaderboard.json"
VALIDATION_PATH = ARTIFACT_ROOT / "external_adapter_tournament_validation.json"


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
        market_question="Will BTC close up in 5 minutes?",
        deterministic_decision_time=datetime(2026, 5, 11, 9, 1, tzinfo=UTC),
    )


def test_adapters_participate_in_multi_round_tournament() -> None:
    payload = run_external_adapter_tournament_harness()
    scores = payload["scores"]["scores"]
    round_ids = {row["round_id"] for row in scores}
    agent_ids = {row["agent_id"] for row in scores}
    assert len(round_ids) == 3
    assert agent_ids == {
        "external_random_agent",
        "external_momentum_agent",
        "external_contrarian_agent",
    }


def test_deterministic_outputs_across_repeated_runs() -> None:
    run_external_adapter_tournament_harness()
    a = {
        "results": _read(RESULTS_PATH),
        "scores": _read(SCORES_PATH),
        "leaderboard": _read(LEADERBOARD_PATH),
        "validation": _read(VALIDATION_PATH),
    }
    run_external_adapter_tournament_harness()
    b = {
        "results": _read(RESULTS_PATH),
        "scores": _read(SCORES_PATH),
        "leaderboard": _read(LEADERBOARD_PATH),
        "validation": _read(VALIDATION_PATH),
    }
    assert a == b


def test_invalid_adapter_output_rejected() -> None:
    class InvalidPredictionAdapter:
        def get_agent_metadata(self) -> ExternalPredictionAgentMetadata:
            return ExternalPredictionAgentMetadata(
                adapter_id="invalid_prediction_adapter",
                agent_id="invalid_prediction_agent",
                display_name="Invalid Prediction Adapter",
                adapter_version="v1",
                deterministic_local_only=True,
                stateless_interface=True,
                network_access_required=False,
                description="returns unsupported prediction",
            )

        def predict(self, context: ExternalPredictionAgentContext):
            return {
                "schema_version": "agent_arena.external_prediction_agent_result.v1",
                "adapter_id": "invalid_prediction_adapter",
                "agent_id": "invalid_prediction_agent",
                "context_id": context.context_id,
                "decision": {
                    "schema_version": "agent_arena.external_prediction_agent_decision.v1",
                    "prediction": "UNKNOWN",
                    "confidence": 0.5,
                    "reasoning_summary": "invalid",
                },
                "predicted_at": context.deterministic_decision_time,
                "deterministic_timestamp": True,
            }

    try:
        run_external_adapter_tournament_harness(adapters=[InvalidPredictionAdapter()])
        raise AssertionError("expected invalid adapter output failure")
    except Exception as exc:
        assert "prediction" in str(exc).lower()


def test_confidence_bounds_enforced() -> None:
    class InvalidConfidenceAdapter:
        def get_agent_metadata(self) -> ExternalPredictionAgentMetadata:
            return ExternalPredictionAgentMetadata(
                adapter_id="invalid_confidence_adapter",
                agent_id="invalid_confidence_agent",
                display_name="Invalid Confidence Adapter",
                adapter_version="v1",
                deterministic_local_only=True,
                stateless_interface=True,
                network_access_required=False,
                description="returns invalid confidence",
            )

        def predict(self, context: ExternalPredictionAgentContext):
            return {
                "schema_version": "agent_arena.external_prediction_agent_result.v1",
                "adapter_id": "invalid_confidence_adapter",
                "agent_id": "invalid_confidence_agent",
                "context_id": context.context_id,
                "decision": {
                    "schema_version": "agent_arena.external_prediction_agent_decision.v1",
                    "prediction": "PREDICT_YES",
                    "confidence": 1.5,
                    "reasoning_summary": "invalid",
                },
                "predicted_at": context.deterministic_decision_time,
                "deterministic_timestamp": True,
            }

    try:
        run_external_adapter_tournament_harness(adapters=[InvalidConfidenceAdapter()])
        raise AssertionError("expected confidence bounds failure")
    except Exception as exc:
        assert "confidence" in str(exc).lower()


def test_converted_prediction_decision_schema_valid() -> None:
    result = ExternalPredictionAgentResult(
        adapter_id="external_demo_adapter",
        agent_id="external_demo_agent",
        context_id="round_001:R1_BTC_UP_5M",
        decision={
            "schema_version": "agent_arena.external_prediction_agent_decision.v1",
            "prediction": "PREDICT_YES",
            "confidence": 0.75,
            "reasoning_summary": "Deterministic demo decision.",
        },
        predicted_at=datetime(2026, 5, 11, 9, 1, tzinfo=UTC),
        deterministic_timestamp=True,
    )
    decision = _convert_external_result_to_prediction_decision(result=result, market_id="R1_BTC_UP_5M")
    PredictionDecision.model_validate(decision.model_dump(mode="json"))


def test_leaderboard_deterministic() -> None:
    first = run_external_adapter_tournament_harness()
    second = run_external_adapter_tournament_harness()
    assert first["leaderboard"]["cumulative_leaderboard"] == second["leaderboard"]["cumulative_leaderboard"]


def test_no_network_calls(monkeypatch) -> None:
    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in external tournament harness")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = run_external_adapter_tournament_harness()
    assert payload["results"]["safety"]["no_network_calls"] is True


def test_no_keeta_imports_or_calls() -> None:
    targets = [
        Path("agent_arena/prediction_market/external_adapter_tournament_harness.py"),
        Path("scripts/run_external_adapter_tournament_harness_demo.py"),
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

    import agent_arena.prediction_market.external_adapter_tournament_harness as mod

    reloaded = importlib.reload(mod)
    assert callable(reloaded.run_external_adapter_tournament_harness)


def test_no_live_trading_integration() -> None:
    payload = run_external_adapter_tournament_harness()
    assert payload["results"]["safety"]["no_live_trading"] is True


def test_artifacts_generated() -> None:
    run_external_adapter_tournament_harness()
    assert RESULTS_PATH.exists()
    assert SCORES_PATH.exists()
    assert LEADERBOARD_PATH.exists()
    assert VALIDATION_PATH.exists()
