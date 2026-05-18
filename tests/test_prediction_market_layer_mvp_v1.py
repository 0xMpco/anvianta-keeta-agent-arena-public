from __future__ import annotations

import ast
import importlib
import socket
from pathlib import Path

from agent_arena.contracts.prediction_market_v1 import (
    PredictionDecision,
    PredictionMarket,
    PredictionSettlement,
)
from agent_arena.prediction_market.engine import (
    DECISIONS_PATH,
    LEADERBOARD_PATH,
    MARKETS_PATH,
    SETTLEMENTS_PATH,
    build_prediction_decisions,
    build_prediction_leaderboard,
    build_prediction_market_demo,
    build_prediction_markets,
    build_prediction_settlements,
    score_prediction_decisions,
)
from scripts.run_prediction_market_demo import run_prediction_market_demo


def test_market_schema_valid() -> None:
    market = build_prediction_markets()[0]
    validated = PredictionMarket.model_validate(market.model_dump(mode="json"))
    assert validated.market_id in {"BTC_UP_5M", "BTC_DOWN_5M", "ETH_UP_5M", "ETH_DOWN_5M"}


def test_decision_schema_valid() -> None:
    decisions = build_prediction_decisions(build_prediction_markets())
    validated = PredictionDecision.model_validate(decisions[0].model_dump(mode="json"))
    assert validated.prediction in {"PREDICT_YES", "PREDICT_NO", "ABSTAIN"}


def test_settlement_schema_valid_and_deterministic() -> None:
    markets = build_prediction_markets()
    first = build_prediction_settlements(markets)
    second = build_prediction_settlements(markets)
    assert [PredictionSettlement.model_validate(row.model_dump(mode="json")).market_id for row in first]
    assert [row.model_dump(mode="json") for row in first] == [row.model_dump(mode="json") for row in second]


def test_leaderboard_deterministic() -> None:
    markets = build_prediction_markets()
    decisions = build_prediction_decisions(markets)
    settlements = build_prediction_settlements(markets)
    scores = score_prediction_decisions(decisions, settlements)
    a = build_prediction_leaderboard(scores)
    b = build_prediction_leaderboard(scores)
    assert [row.model_dump(mode="json") for row in a] == [row.model_dump(mode="json") for row in b]


def test_abstain_does_not_lose_stake() -> None:
    markets = build_prediction_markets()
    decisions = build_prediction_decisions(markets)
    settlements = build_prediction_settlements(markets)
    scores = score_prediction_decisions(decisions, settlements)
    abstain_scores = [row for row in scores if row.prediction == "ABSTAIN"]
    assert len(abstain_scores) > 0
    assert all(row.score_delta == 0.0 for row in abstain_scores)


def test_correct_yes_no_gets_positive_score() -> None:
    markets = build_prediction_markets()
    decisions = build_prediction_decisions(markets)
    settlements = build_prediction_settlements(markets)
    scores = score_prediction_decisions(decisions, settlements)
    directional = [row for row in scores if row.prediction in {"PREDICT_YES", "PREDICT_NO"}]
    assert any(row.score_delta > 0 for row in directional)


def test_incorrect_yes_no_gets_negative_score() -> None:
    markets = build_prediction_markets()
    decisions = build_prediction_decisions(markets)
    settlements = build_prediction_settlements(markets)
    scores = score_prediction_decisions(decisions, settlements)
    directional = [row for row in scores if row.prediction in {"PREDICT_YES", "PREDICT_NO"}]
    assert any(row.score_delta < 0 for row in directional)


def test_no_network_calls(monkeypatch) -> None:
    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in prediction market demo")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = run_prediction_market_demo()
    assert payload["leaderboard"]["safety"]["no_network_calls"] is True


def test_demo_artifacts_created() -> None:
    build_prediction_market_demo()
    assert MARKETS_PATH.exists()
    assert DECISIONS_PATH.exists()
    assert SETTLEMENTS_PATH.exists()
    assert LEADERBOARD_PATH.exists()


def _import_targets(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
    return imports


def test_no_keeta_submit_import_or_call() -> None:
    targets = [
        Path("agent_arena/prediction_market/engine.py"),
        Path("scripts/run_prediction_market_demo.py"),
    ]
    imports = []
    for path in targets:
        imports.extend(_import_targets(path))
    assert not any("keeta" in name.lower() for name in imports)

    import agent_arena.prediction_market.engine as engine_mod

    reloaded = importlib.reload(engine_mod)
    assert callable(reloaded.build_prediction_market_demo)
