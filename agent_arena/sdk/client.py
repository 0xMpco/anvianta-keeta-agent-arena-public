from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.contracts.agent_decision import AgentAction, AgentDecisionV1
from agent_arena.contracts.market_context import MarketContextV1
from agent_arena.kernel.agent_registry import AgentRegistryEntryV1, AgentRegistryV1
from agent_arena.kernel.decision_intake import DecisionIntake, DecisionIntakeError
from agent_arena.security.agent_id import validate_agent_id
from agent_arena.storage.jsonl_store import read_jsonl

SDK_AGENT_ENTRIES: tuple[dict[str, Any], ...] = (
    {
        "agent_id": "sdk_no_trade_agent",
        "display_name": "SDK No Trade Agent",
        "mode": "SIGNAL_ARENA_V1",
        "starting_equity": 10000.0,
        "max_exposure": 0.5,
        "max_drawdown": 0.3,
        "status": "ACTIVE",
        "created_at": "2026-05-07T12:00:00Z",
        "metadata": {
            "strategy_hint": "sdk_no_trade_example",
            "strategy_label": "Capital Preservation",
            "strategy_description": "Benchmark abstain agent with no directional trading.",
            "version": "sdk-alpha",
        },
    },
    {
        "agent_id": "sdk_momentum_agent",
        "display_name": "SDK Momentum Agent",
        "mode": "SIGNAL_ARENA_V1",
        "starting_equity": 10000.0,
        "max_exposure": 0.5,
        "max_drawdown": 0.3,
        "status": "ACTIVE",
        "created_at": "2026-05-07T12:00:00Z",
        "metadata": {
            "strategy_hint": "sdk_momentum_example",
            "strategy_label": "Momentum",
            "strategy_description": "Simple trend-follow example using higher-timeframe alignment.",
            "version": "sdk-alpha",
        },
    },
    {
        "agent_id": "sdk_contrarian_agent",
        "display_name": "SDK Contrarian Agent",
        "mode": "SIGNAL_ARENA_V1",
        "starting_equity": 10000.0,
        "max_exposure": 0.5,
        "max_drawdown": 0.3,
        "status": "ACTIVE",
        "created_at": "2026-05-07T12:00:00Z",
        "metadata": {
            "strategy_hint": "sdk_contrarian_example",
            "strategy_label": "Contrarian",
            "strategy_description": "Simple opposite-of-momentum example.",
            "version": "sdk-alpha",
        },
    },
    {
        "agent_id": "sdk_risk_monk_agent",
        "display_name": "SDK Risk Monk Agent",
        "mode": "SIGNAL_ARENA_V1",
        "starting_equity": 10000.0,
        "max_exposure": 0.5,
        "max_drawdown": 0.3,
        "status": "ACTIVE",
        "created_at": "2026-05-07T12:00:00Z",
        "metadata": {
            "strategy_hint": "sdk_risk_monk_example",
            "strategy_label": "Risk Monk",
            "strategy_description": "Rare trader that prioritizes cleaner and lower-volatility contexts.",
            "version": "sdk-alpha",
        },
    },
    {
        "agent_id": "sdk_trend_rider_agent",
        "display_name": "SDK Trend Rider Agent",
        "mode": "SIGNAL_ARENA_V1",
        "starting_equity": 10000.0,
        "max_exposure": 0.5,
        "max_drawdown": 0.3,
        "status": "ACTIVE",
        "created_at": "2026-05-07T12:00:00Z",
        "metadata": {
            "strategy_hint": "sdk_trend_rider_example",
            "strategy_label": "Trend Rider",
            "strategy_description": "Trend-follow demo agent with directional bias under alignment.",
            "version": "sdk-alpha",
        },
    },
    {
        "agent_id": "sdk_volatility_guard_agent",
        "display_name": "SDK Volatility Guard Agent",
        "mode": "SIGNAL_ARENA_V1",
        "starting_equity": 10000.0,
        "max_exposure": 0.5,
        "max_drawdown": 0.3,
        "status": "ACTIVE",
        "created_at": "2026-05-07T12:00:00Z",
        "metadata": {
            "strategy_hint": "sdk_volatility_guard_example",
            "strategy_label": "Volatility Guard",
            "strategy_description": "Volatility-aware trend participant that abstains in high-volatility regimes.",
            "version": "sdk-alpha",
        },
    },
    {
        "agent_id": "sdk_range_fade_agent",
        "display_name": "SDK Range Fade Agent",
        "mode": "SIGNAL_ARENA_V1",
        "starting_equity": 10000.0,
        "max_exposure": 0.5,
        "max_drawdown": 0.3,
        "status": "ACTIVE",
        "created_at": "2026-05-07T12:00:00Z",
        "metadata": {
            "strategy_hint": "sdk_range_fade_example",
            "strategy_label": "Range Fade",
            "strategy_description": "Range context mean-reversion demo agent with abstain fallback.",
            "version": "sdk-alpha",
        },
    },
)


def _utc_now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


class ArenaClient:
    def __init__(
        self,
        *,
        contexts_path: Path | None = None,
        decisions_path: Path | None = None,
        agents_path: Path | None = None,
        leaderboard_path: Path | None = None,
        manifest_path: Path | None = None,
    ) -> None:
        root = Path(__file__).resolve().parents[2]
        self.contexts_path = contexts_path or (root / "tests" / "fixtures" / "market_context_fixture_v1.jsonl")
        self.decisions_path = decisions_path or (root / "runtime" / "decisions" / "decisions_v1.jsonl")
        self.agents_path = agents_path or (root / "runtime" / "agents" / "agents_v1.json")
        self.leaderboard_path = leaderboard_path or (root / "runtime" / "leaderboard" / "leaderboard_v1.json")
        self.manifest_path = manifest_path or (root / "runtime" / "arena_rounds" / "round_manifest_v1.json")
        self.replay_window_path = root / "runtime" / "contexts" / "replay_window_v1.jsonl"
        self.replay_metadata_path = root / "runtime" / "contexts" / "replay_window_metadata_v1.json"
        self._intake = DecisionIntake(context_fixture_path=self.contexts_path, decisions_output_path=self.decisions_path)

    def validate_local_setup(self) -> dict[str, Any]:
        paths = {
            "contexts_path": self.contexts_path,
            "decisions_path": self.decisions_path,
            "agents_path": self.agents_path,
            "leaderboard_path": self.leaderboard_path,
            "manifest_path": self.manifest_path,
        }
        missing = [name for name, path in paths.items() if not path.exists() and name != "decisions_path"]
        if missing:
            raise FileNotFoundError(f"Missing required local artifacts: {', '.join(missing)}")
        return {"status": "OK", "paths": {name: str(path) for name, path in paths.items()}}

    def load_contexts(self) -> list[MarketContextV1]:
        rows = read_jsonl(self.contexts_path)
        contexts = [MarketContextV1.model_validate(row) for row in rows]
        contexts.sort(key=lambda row: row.base_ts)
        return contexts

    def get_latest_context(self) -> MarketContextV1:
        contexts = self.load_contexts()
        if not contexts:
            raise ValueError("No contexts available.")
        return contexts[-1]

    def get_context_by_id(self, context_id: str) -> MarketContextV1:
        for ctx in self.load_contexts():
            if ctx.context_id == context_id:
                return ctx
        raise KeyError(f"Unknown context_id: {context_id}")

    def build_decision(
        self,
        *,
        agent_id: str,
        context_id: str,
        action: AgentAction | str,
        confidence: float,
        target_exposure: float,
        reasoning: str,
        feature_refs_used: list[str] | None = None,
        stop_loss_pct: float | None = None,
        take_profit_pct: float | None = None,
        sdk_version: str = "sdk-alpha",
    ) -> AgentDecisionV1:
        validate_agent_id(agent_id, field_name="agent_id")
        self.get_context_by_id(context_id)
        return AgentDecisionV1(
            agent_id=agent_id,
            context_id=context_id,
            action=action,  # type: ignore[arg-type]
            confidence=confidence,
            target_exposure=target_exposure,
            stop_loss_pct=stop_loss_pct,
            take_profit_pct=take_profit_pct,
            reasoning=reasoning,
            feature_refs_used=feature_refs_used or [],
            created_at=_utc_now(),
            signing_algorithm="LEGACY_UNSIGNED_DEMO_ONLY",
            sdk_version=sdk_version,
        )

    def submit_decision(self, decision: AgentDecisionV1 | dict[str, Any], *, external_mode: bool = False) -> dict[str, Any]:
        payload = decision.model_dump(mode="json") if isinstance(decision, AgentDecisionV1) else dict(decision)
        try:
            record = self._intake.submit(payload, external_mode=external_mode)
        except DecisionIntakeError as exc:
            return {"status": "REJECTED", "error": str(exc), "decision": payload}
        out = dict(record)
        out["status"] = "ACCEPTED"
        out["decision_hash"] = (record.get("decision") or {}).get("payload_hash")
        return out

    def list_agents(self) -> list[AgentRegistryEntryV1]:
        payload = json.loads(self.agents_path.read_text(encoding="utf-8"))
        registry = AgentRegistryV1.model_validate(payload)
        return registry.agents

    def get_leaderboard(self) -> dict[str, Any]:
        return json.loads(self.leaderboard_path.read_text(encoding="utf-8"))

    def get_latest_manifest(self) -> dict[str, Any]:
        return json.loads(self.manifest_path.read_text(encoding="utf-8"))

    def load_replay_window(self) -> dict[str, Any]:
        rows = read_jsonl(self.replay_window_path)
        metadata = {}
        if self.replay_metadata_path.exists():
            metadata = json.loads(self.replay_metadata_path.read_text(encoding="utf-8"))
        return {"metadata": metadata, "rows": rows}

    def build_replay_window(self, *, rows: int = 100, start_index: int = 0, symbol: str = "BTCUSDT") -> dict[str, Any]:
        root = Path(__file__).resolve().parents[2]
        done = subprocess.run(
            [
                "python3",
                "-m",
                "scripts.build_replay_window",
                "--rows",
                str(rows),
                "--start-index",
                str(start_index),
                "--symbol",
                symbol,
            ],
            cwd=str(root),
            check=True,
            capture_output=True,
            text=True,
        )
        return json.loads(done.stdout.strip() or "{}")

    def ensure_sdk_agents_registered(self) -> dict[str, Any]:
        payload = json.loads(self.agents_path.read_text(encoding="utf-8"))
        registry = AgentRegistryV1.model_validate(payload)
        existing_ids = {agent.agent_id for agent in registry.agents}
        added: list[str] = []
        for row in SDK_AGENT_ENTRIES:
            if row["agent_id"] in existing_ids:
                continue
            agent = AgentRegistryEntryV1.model_validate(row)
            registry.agents.append(agent)
            existing_ids.add(agent.agent_id)
            added.append(agent.agent_id)
        if added:
            data = registry.model_dump(mode="json")
            self.agents_path.parent.mkdir(parents=True, exist_ok=True)
            self.agents_path.write_text(json.dumps(data, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        return {"status": "OK", "added": added, "agent_count": len(registry.agents)}
