from __future__ import annotations

import ast
import importlib
import json
import socket
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from agent_arena.contracts.demo_trading_account_v1 import DemoTradingRiskLimits
from agent_arena.demo_trading.tournament_engine import DemoTradingRoundPlan, DemoTradingTournamentEngine
from scripts.run_demo_trading_tournament_demo import ARTIFACT_DIR, run_demo_trading_tournament_demo


def _limits() -> DemoTradingRiskLimits:
    return DemoTradingRiskLimits(
        initial_balance=Decimal("10000"),
        fee_bps=0.0,
        slippage_bps=0.0,
        max_exposure_notional=Decimal("100000"),
        max_leverage=Decimal("10"),
        max_drawdown_pct=0.2,
        allowed_markets=["BTCUSDT"],
        allow_negative_balance=False,
    )


def _dt(hour: int, minute: int) -> datetime:
    return datetime(2026, 5, 11, hour, minute, 0, tzinfo=UTC)


def _plan() -> DemoTradingRoundPlan:
    from agent_arena.contracts.demo_trading_account_v1 import DemoTradingActionRequest

    return DemoTradingRoundPlan(
        round_id="r001",
        round_index=1,
        started_at=_dt(10, 0),
        ended_at=_dt(10, 4),
        price_fixtures={"BTCUSDT": {_dt(10, 1): Decimal("100"), _dt(10, 2): Decimal("110"), _dt(10, 3): Decimal("90"), _dt(10, 4): Decimal("95")}},
        action_sequence_by_agent={
            "agt1": [
                DemoTradingActionRequest(agent_id="agt1", market="BTCUSDT", action="OPEN_LONG", quantity=Decimal("10"), submitted_at=_dt(10, 1)),
                DemoTradingActionRequest(agent_id="agt1", market="BTCUSDT", action="CLOSE", submitted_at=_dt(10, 2)),
            ],
            "agt2": [
                DemoTradingActionRequest(agent_id="agt2", market="BTCUSDT", action="OPEN_SHORT", quantity=Decimal("10"), submitted_at=_dt(10, 1)),
                DemoTradingActionRequest(agent_id="agt2", market="BTCUSDT", action="CLOSE", submitted_at=_dt(10, 2)),
            ],
        },
    )


def _engine() -> DemoTradingTournamentEngine:
    limits = _limits()
    return DemoTradingTournamentEngine(
        tournament_id="t_demo",
        tournament_name="t_demo",
        risk_limits_by_agent={"agt1": limits, "agt2": limits},
        round_plans=[_plan()],
    )


def test_tournament_initialization_deterministic() -> None:
    run1 = _engine().run(generated_at=_dt(11, 0))
    run2 = _engine().run(generated_at=_dt(11, 0))
    assert run1.tournament.model_dump(mode="json") == run2.tournament.model_dump(mode="json")


def test_multiple_agents_receive_isolated_accounts() -> None:
    run = _engine().run(generated_at=_dt(11, 0))
    ids = [row.account_id for row in run.results]
    assert len(ids) == 2
    assert len(set(ids)) == 2


def test_per_agent_action_sequences_are_deterministic() -> None:
    engine = _engine()
    run = engine.run(generated_at=_dt(11, 0))
    a1_rows = [row for row in run.rounds[0].action_sequence_by_agent["agt1"]]
    assert [row["action"] for row in a1_rows] == ["OPEN_LONG", "CLOSE"]
    assert a1_rows[0]["submitted_at"] == _dt(10, 1).isoformat()


def test_final_equity_scoring_deterministic() -> None:
    run = _engine().run(generated_at=_dt(11, 0))
    a1 = next(row for row in run.results if row.agent_id == "agt1")
    a2 = next(row for row in run.results if row.agent_id == "agt2")
    assert a1.final_equity == Decimal("10100.00000000")
    assert a2.final_equity == Decimal("9900.00000000")


def test_realized_pnl_scoring_deterministic() -> None:
    run = _engine().run(generated_at=_dt(11, 0))
    a1 = next(row for row in run.results if row.agent_id == "agt1")
    a2 = next(row for row in run.results if row.agent_id == "agt2")
    assert a1.realized_pnl == Decimal("100.00000000")
    assert a2.realized_pnl == Decimal("-100.00000000")


def test_drawdown_penalty_deterministic() -> None:
    run = _engine().run(generated_at=_dt(11, 0))
    a1 = next(row for row in run.results if row.agent_id == "agt1")
    a2 = next(row for row in run.results if row.agent_id == "agt2")
    assert a1.drawdown_penalty == Decimal("0E-8")
    assert a2.drawdown_penalty == Decimal("100.00000000")


def test_risk_violation_penalty_deterministic() -> None:
    run = _engine().run(generated_at=_dt(11, 0))
    assert all(row.risk_penalty == Decimal("0E-8") for row in run.results)


def test_disqualification_flag_deterministic() -> None:
    from agent_arena.contracts.demo_trading_account_v1 import DemoTradingActionRequest

    limits = DemoTradingRiskLimits(
        initial_balance=Decimal("10000"),
        fee_bps=0.0,
        slippage_bps=0.0,
        max_exposure_notional=Decimal("100000"),
        max_leverage=Decimal("10"),
        max_drawdown_pct=0.01,
        allowed_markets=["BTCUSDT"],
        allow_negative_balance=False,
    )
    plan = DemoTradingRoundPlan(
        round_id="r_dq",
        round_index=1,
        started_at=_dt(12, 0),
        ended_at=_dt(12, 3),
        price_fixtures={"BTCUSDT": {_dt(12, 1): Decimal("100"), _dt(12, 2): Decimal("80"), _dt(12, 3): Decimal("80")}},
        action_sequence_by_agent={
            "bad": [
                DemoTradingActionRequest(agent_id="bad", market="BTCUSDT", action="OPEN_LONG", quantity=Decimal("100"), submitted_at=_dt(12, 1)),
                DemoTradingActionRequest(agent_id="bad", market="BTCUSDT", action="HOLD", submitted_at=_dt(12, 2)),
            ],
            "good": [
                DemoTradingActionRequest(agent_id="good", market="BTCUSDT", action="HOLD", submitted_at=_dt(12, 1)),
            ],
        },
    )
    engine = DemoTradingTournamentEngine(
        tournament_id="t_dq",
        tournament_name="t_dq",
        risk_limits_by_agent={"bad": limits, "good": limits},
        round_plans=[plan],
    )
    run = engine.run(generated_at=_dt(13, 0))
    bad = next(row for row in run.results if row.agent_id == "bad")
    assert bad.disqualified is True
    assert bad.disqualification_reason == "MAX_DRAWDOWN_BREACH"


def test_leaderboard_sorted_deterministically() -> None:
    run = _engine().run(generated_at=_dt(11, 0))
    ordered_scores = [row.cumulative_score for row in run.leaderboard]
    assert ordered_scores == sorted(ordered_scores, reverse=True)
    assert run.leaderboard[0].agent_id == "agt1"


def test_artifacts_generated() -> None:
    payload = run_demo_trading_tournament_demo()
    assert payload["status"] == "OK"
    assert (ARTIFACT_DIR / "demo_trading_tournament.json").exists()
    assert (ARTIFACT_DIR / "demo_trading_tournament_rounds.json").exists()
    assert (ARTIFACT_DIR / "demo_trading_tournament_results.json").exists()
    assert (ARTIFACT_DIR / "demo_trading_tournament_leaderboard.json").exists()
    assert (ARTIFACT_DIR / "demo_trading_tournament_summary.json").exists()
    summary = json.loads((ARTIFACT_DIR / "demo_trading_tournament_summary.json").read_text(encoding="utf-8"))
    assert summary["no_network_calls"] is True


def test_no_network_calls(monkeypatch) -> None:
    def _fail_network(*args, **kwargs):  # noqa: ANN001, ANN002
        raise AssertionError("network call attempted in demo trading tournament engine")

    monkeypatch.setattr(socket, "create_connection", _fail_network)
    payload = run_demo_trading_tournament_demo()
    assert payload["safety"]["no_network_calls"] is True


def _import_targets(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
    return imports


def test_no_keeta_imports_calls() -> None:
    targets = [
        Path("agent_arena/demo_trading/tournament_engine.py"),
        Path("agent_arena/contracts/demo_trading_tournament_v1.py"),
        Path("scripts/run_demo_trading_tournament_demo.py"),
    ]
    imports: list[str] = []
    for path in targets:
        imports.extend(_import_targets(path))
    assert not any("keeta" in name.lower() for name in imports)

    import agent_arena.demo_trading.tournament_engine as mod

    reloaded = importlib.reload(mod)
    assert hasattr(reloaded, "DemoTradingTournamentEngine")


def test_no_live_trading_integration() -> None:
    targets = [
        Path("agent_arena/demo_trading/tournament_engine.py"),
        Path("scripts/run_demo_trading_tournament_demo.py"),
    ]
    imports: list[str] = []
    for path in targets:
        imports.extend(_import_targets(path))
    forbidden = {"ccxt", "binance", "bybit", "kraken", "coinbase", "polymarket", "web3"}
    for name in imports:
        root = name.split(".")[0].lower()
        assert root not in forbidden
