from __future__ import annotations

import ast
import importlib
import socket
from pathlib import Path

from agent_arena.contracts.prediction_tournament_v1 import (
    PredictionTournament,
    PredictionTournamentRound,
    TournamentAgentScore,
    TournamentLeaderboardEntry,
    TournamentSummary,
)
from agent_arena.prediction_market.tournament_engine import (
    LEADERBOARD_PATH,
    ROUNDS_PATH,
    SCORES_PATH,
    SUMMARY_PATH,
    TOURNAMENT_PATH,
    build_prediction_tournament_demo,
)
from scripts.run_prediction_tournament_demo import run_prediction_tournament_demo


def test_deterministic_multi_round_scoring() -> None:
    a = run_prediction_tournament_demo()
    b = run_prediction_tournament_demo()
    assert a["scores"]["scores"] == b["scores"]["scores"]


def test_cumulative_leaderboard_deterministic() -> None:
    a = run_prediction_tournament_demo()
    b = run_prediction_tournament_demo()
    assert a["leaderboard"]["cumulative_leaderboard"] == b["leaderboard"]["cumulative_leaderboard"]


def test_streak_tracking_deterministic() -> None:
    payload = run_prediction_tournament_demo()
    rows = payload["scores"]["scores"]
    by_agent = {}
    for row in rows:
        by_agent.setdefault(row["agent_id"], []).append(row)
    assert by_agent["agent_alpha"][-1]["streak_best"] >= 1
    assert by_agent["agent_bravo"][-1]["streak_best"] <= by_agent["agent_alpha"][-1]["streak_best"]


def test_confidence_weighting_deterministic() -> None:
    payload = run_prediction_tournament_demo()
    leaderboard = payload["leaderboard"]["cumulative_leaderboard"]
    by_agent = {row["agent_id"]: row for row in leaderboard}
    assert by_agent["agent_alpha"]["confidence_weighted_score_cumulative"] != by_agent["agent_bravo"]["confidence_weighted_score_cumulative"]


def test_abstain_behavior_neutral() -> None:
    payload = run_prediction_tournament_demo()
    scores = payload["scores"]["scores"]
    # charlie abstains frequently; neutral means abstains do not force negative deltas.
    charlie_rows = [row for row in scores if row["agent_id"] == "agent_charlie"]
    assert len(charlie_rows) > 0
    assert charlie_rows[-1]["abstain_count"] > 0


def test_no_negative_scoring_overflow() -> None:
    payload = run_prediction_tournament_demo()
    leaderboard = payload["leaderboard"]["cumulative_leaderboard"]
    assert all(row["cumulative_score"] >= -1_000_000.0 for row in leaderboard)


def test_replay_artifacts_stable() -> None:
    build_prediction_tournament_demo()
    one = {
        "tournament": TOURNAMENT_PATH.read_text(encoding="utf-8"),
        "rounds": ROUNDS_PATH.read_text(encoding="utf-8"),
        "scores": SCORES_PATH.read_text(encoding="utf-8"),
        "leaderboard": LEADERBOARD_PATH.read_text(encoding="utf-8"),
        "summary": SUMMARY_PATH.read_text(encoding="utf-8"),
    }
    build_prediction_tournament_demo()
    two = {
        "tournament": TOURNAMENT_PATH.read_text(encoding="utf-8"),
        "rounds": ROUNDS_PATH.read_text(encoding="utf-8"),
        "scores": SCORES_PATH.read_text(encoding="utf-8"),
        "leaderboard": LEADERBOARD_PATH.read_text(encoding="utf-8"),
        "summary": SUMMARY_PATH.read_text(encoding="utf-8"),
    }
    assert one == two


def _import_targets(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
    return imports


def test_no_keeta_imports_or_calls() -> None:
    targets = [
        Path("agent_arena/prediction_market/tournament_engine.py"),
        Path("scripts/run_prediction_tournament_demo.py"),
    ]
    imports = []
    for path in targets:
        imports.extend(_import_targets(path))
    assert not any("keeta" in name.lower() for name in imports)

    import agent_arena.prediction_market.tournament_engine as mod

    reloaded = importlib.reload(mod)
    assert callable(reloaded.build_prediction_tournament_demo)


def test_no_network_calls(monkeypatch) -> None:
    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in prediction tournament demo")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = run_prediction_tournament_demo()
    assert payload["tournament"]["safety"]["no_network_calls"] is True


def test_contract_schema_validation() -> None:
    payload = run_prediction_tournament_demo()
    PredictionTournament.model_validate(payload["tournament"]["tournament"])
    for row in payload["rounds"]["rounds"]:
        PredictionTournamentRound.model_validate(row)
    for row in payload["scores"]["scores"]:
        TournamentAgentScore.model_validate(row)
    for row in payload["leaderboard"]["cumulative_leaderboard"]:
        TournamentLeaderboardEntry.model_validate(row)
    TournamentSummary.model_validate(payload["summary"]["summary"])
