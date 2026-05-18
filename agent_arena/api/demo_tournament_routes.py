"""Demo tournament API routes — Krok 108 / 109 / 119 / 120 / 123 / 124 / 125.

Provides a lightweight, fully in-memory deterministic demo tournament loop for
external agents such as OpenClaw to register, submit decisions, trigger a tick,
and read back ranked leaderboard state.

Safety boundaries:
- Paper/demo only.
- No live trading, no custody, no wallets, no private keys.
- No Keeta live/testnet submit logic.
- No Polymarket/Kalshi live execution.
- All state is local and deterministic.
"""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from agent_arena.api.activity_feed import (
    list_activity_events,
    log_activity_event,
    reset_activity_feed,
)
from agent_arena.data_sources import (
    build_intelligence_chart_payload,
    build_intelligence_context_payload,
    build_market_context_payload,
)
from agent_arena.security.agent_id import validate_agent_id

ROOT = Path(__file__).resolve().parents[3]
DEMO_TOURNAMENT_STATE_PATH = ROOT / "runtime" / "demo_tournament" / "latest_state.json"
DEMO_AGENT_REQUEST_PATH = ROOT / "runtime" / "demo_tournament" / "latest_agent_decision_request.json"

ALLOWED_ACTIONS: set[str] = {"HOLD", "BUY_YES", "BUY_NO", "OPEN_LONG", "OPEN_SHORT", "CLOSE"}

# ── Krok 123: Built-in demo agent profiles ────────────────────────────────────

DEMO_AGENT_IDS: set[str] = {
    "momentum_demo_agent",
    "contrarian_demo_agent",
    "cautious_hold_agent",
    "volatility_hunter_agent",
}

DEMO_AGENT_PROFILES: list[dict[str, Any]] = [
    {
        "agent_id": "momentum_demo_agent",
        "display_name": "Momentum Demo",
        "agent_type": "demo_builtin",
        "strategy_profile": "momentum",
        "risk_style": "moderate",
        "description": "Follows the fixture hint direction — BUY_YES on UP, BUY_NO on DOWN.",
    },
    {
        "agent_id": "contrarian_demo_agent",
        "display_name": "Contrarian Demo",
        "agent_type": "demo_builtin",
        "strategy_profile": "contrarian",
        "risk_style": "aggressive",
        "description": "Takes the opposite side — BUY_NO on UP, BUY_YES on DOWN.",
    },
    {
        "agent_id": "cautious_hold_agent",
        "display_name": "Cautious Hold",
        "agent_type": "demo_builtin",
        "strategy_profile": "cautious",
        "risk_style": "conservative",
        "description": "HOLDs unless fixture magnitude > 0.75; then follows direction.",
    },
    {
        "agent_id": "volatility_hunter_agent",
        "display_name": "Volatility Hunter",
        "agent_type": "demo_builtin",
        "strategy_profile": "volatility_hunter",
        "risk_style": "aggressive",
        "description": "OPEN_LONG on high-magnitude UP, OPEN_SHORT on high-magnitude DOWN.",
    },
]

# Deterministic fixture: cycle through these round outcomes on each tick
_DEMO_ROUND_FIXTURES: list[dict[str, Any]] = [
    {"market_id": "btc_5m_demo", "direction": "UP",   "magnitude": 0.80},
    {"market_id": "btc_5m_demo", "direction": "DOWN",  "magnitude": 0.65},
    {"market_id": "btc_5m_demo", "direction": "UP",   "magnitude": 0.90},
    {"market_id": "btc_5m_demo", "direction": "DOWN",  "magnitude": 0.50},
    {"market_id": "btc_5m_demo", "direction": "UP",   "magnitude": 0.75},
    {"market_id": "btc_5m_demo", "direction": "DOWN",  "magnitude": 0.70},
    {"market_id": "btc_5m_demo", "direction": "UP",   "magnitude": 0.85},
    {"market_id": "btc_5m_demo", "direction": "DOWN",  "magnitude": 0.60},
]

DEMO_MARKETS = [
    {"market_id": "btc_5m_demo", "symbol": "BTC/USD", "type": "prediction", "description": "BTC 5-min direction (demo)"},
    {"market_id": "eth_5m_demo", "symbol": "ETH/USD", "type": "prediction", "description": "ETH 5-min direction (demo)"},
]


def _canonical_hash(obj: Any) -> str:
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return f"sha256:{hashlib.sha256(text.encode('utf-8')).hexdigest()}"


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _round_id(tick: int) -> str:
    return f"demo_round_{tick:04d}"


def _score_action(action: str, direction: str, magnitude: float) -> float:
    """Deterministic score mapping for demo tournament tick."""
    if action in {"BUY_YES", "OPEN_LONG"}:
        return round(magnitude if direction == "UP" else -magnitude * 0.8, 4)
    if action in {"BUY_NO", "OPEN_SHORT"}:
        return round(magnitude if direction == "DOWN" else -magnitude * 0.8, 4)
    if action in {"HOLD", "CLOSE"}:
        return 0.05
    return 0.0


def _correct_direction(action: str, direction: str) -> bool | None:
    """Return True/False if action was directionally correct, None for neutral."""
    if action in {"BUY_YES", "OPEN_LONG"}:
        return direction == "UP"
    if action in {"BUY_NO", "OPEN_SHORT"}:
        return direction == "DOWN"
    return None


def _score_reason(action: str, direction: str, magnitude: float, score_delta: float) -> str:
    """Human-readable explanation for a score delta (Krok 125)."""
    if action in {"BUY_YES", "OPEN_LONG"}:
        if direction == "UP":
            return f"Correct UP call: +{magnitude:.2f} (magnitude)"
        return f"Wrong direction (got DOWN): -{magnitude * 0.8:.2f}"
    if action in {"BUY_NO", "OPEN_SHORT"}:
        if direction == "DOWN":
            return f"Correct DOWN call: +{magnitude:.2f} (magnitude)"
        return f"Wrong direction (got UP): -{magnitude * 0.8:.2f}"
    if action in {"HOLD", "CLOSE"}:
        return "Neutral position: +0.05 (safe hold bonus)"
    return "Unknown action: 0.0"


# ── Krok 124: Deterministic auto-decide logic ─────────────────────────────────

def _auto_decide_action(strategy_profile: str, direction: str, magnitude: float) -> str:
    """Return a deterministic action for a demo agent given the fixture hint."""
    if strategy_profile == "momentum":
        return "BUY_YES" if direction == "UP" else "BUY_NO"
    if strategy_profile == "contrarian":
        return "BUY_NO" if direction == "UP" else "BUY_YES"
    if strategy_profile == "cautious":
        if magnitude > 0.75:
            return "BUY_YES" if direction == "UP" else "BUY_NO"
        return "HOLD"
    if strategy_profile == "volatility_hunter":
        if magnitude > 0.70:
            return "OPEN_LONG" if direction == "UP" else "OPEN_SHORT"
        return "HOLD"
    return "HOLD"


@dataclass
class _AgentRow:
    agent_id: str
    display_name: str
    agent_type: str
    description: str
    registered_at: str
    cumulative_score: float = 0.0
    decision_count: int = 0
    last_action: str | None = None
    strategy_profile: str = ""
    risk_style: str = ""


@dataclass
class _DemoTournamentStore:
    tournament_id: str
    tick_count: int = 0
    agents: dict[str, _AgentRow] = field(default_factory=dict)
    pending_decisions: list[dict[str, Any]] = field(default_factory=list)
    decision_history: list[dict[str, Any]] = field(default_factory=list)
    tick_history: list[dict[str, Any]] = field(default_factory=list)


_STORE: _DemoTournamentStore | None = None


def _store() -> _DemoTournamentStore:
    global _STORE
    if _STORE is None:
        _STORE = _DemoTournamentStore(tournament_id="demo_tournament_v1")
    return _STORE


def reset_demo_tournament_store() -> None:
    global _STORE
    _STORE = None
    reset_activity_feed()


def _build_leaderboard(agents: dict[str, _AgentRow]) -> list[dict[str, Any]]:
    rows = sorted(agents.values(), key=lambda a: a.cumulative_score, reverse=True)
    return [
        {
            "rank": idx + 1,
            "agent_id": a.agent_id,
            "display_name": a.display_name,
            "cumulative_score": round(a.cumulative_score, 4),
            "decision_count": a.decision_count,
            "last_action": a.last_action,
        }
        for idx, a in enumerate(rows)
    ]


def _state_snapshot(st: _DemoTournamentStore) -> dict[str, Any]:
    leaderboard = _build_leaderboard(st.agents)
    active_round_id = _round_id(st.tick_count + 1)
    # Build round_history from tick_history (Krok 125)
    round_history = st.tick_history[-20:]
    latest_round_summary: dict[str, Any] | None = round_history[-1] if round_history else None
    payload = {
        "tournament_id": st.tournament_id,
        "demo_mode": True,
        "active_round_id": active_round_id,
        "tick_count": st.tick_count,
        "agents": {
            aid: {
                "agent_id": a.agent_id,
                "display_name": a.display_name,
                "agent_type": a.agent_type,
                "strategy_profile": a.strategy_profile,
                "risk_style": a.risk_style,
                "description": a.description,
                "registered_at": a.registered_at,
                "cumulative_score": round(a.cumulative_score, 4),
                "decision_count": a.decision_count,
                "last_action": a.last_action,
            }
            for aid, a in st.agents.items()
        },
        "markets": DEMO_MARKETS,
        "pending_decisions": st.pending_decisions,
        "decision_history": st.decision_history[-50:],
        "tick_history": st.tick_history[-20:],
        "round_history": round_history,
        "latest_round_summary": latest_round_summary,
        "leaderboard": leaderboard,
        "scores": {a.agent_id: round(a.cumulative_score, 4) for a in st.agents.values()},
        "updated_at": _utc_now(),
    }
    payload["local_hash"] = _canonical_hash({
        "tournament_id": payload["tournament_id"],
        "tick_count": payload["tick_count"],
        "scores": payload["scores"],
    })
    return payload


def _persist_state(st: _DemoTournamentStore) -> None:
    snap = _state_snapshot(st)
    DEMO_TOURNAMENT_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEMO_TOURNAMENT_STATE_PATH.write_text(
        json.dumps(snap, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )


def _build_round_context(st: _DemoTournamentStore) -> dict[str, Any]:
    """Build the machine-readable round context served to external agents."""
    active_round_id = _round_id(st.tick_count + 1)
    market = DEMO_MARKETS[0]
    market_id = market["market_id"]
    allowed = sorted(ALLOWED_ACTIONS)

    prompt = (
        f"You are participating in ANVIANTA demo tournament {st.tournament_id}, "
        f"round {active_round_id}.\n\n"
        f"Market: {market['description']} ({market_id}).\n"
        f"Your task: predict whether BTC/USD price will move UP or DOWN in the next 5 minutes.\n\n"
        f"Submit ONE decision using the allowed actions: {', '.join(allowed)}.\n\n"
        f"Scoring:\n"
        f"  BUY_YES / OPEN_LONG  — +magnitude if direction is UP, -magnitude×0.8 if DOWN\n"
        f"  BUY_NO  / OPEN_SHORT — +magnitude if direction is DOWN, -magnitude×0.8 if UP\n"
        f"  HOLD    / CLOSE      — +0.05 (safe/neutral action, always positive)\n\n"
        f"Submit your decision via POST /external/decisions with:\n"
        f"  agent_id, round_id='{active_round_id}', market_id='{market_id}',\n"
        f"  action, confidence (0.0–1.0), and reasoning.\n\n"
        f"This is a demo/paper tournament. No real funds. No live execution. No custody."
    )

    leaderboard = _build_leaderboard(st.agents)
    market_ctx = build_market_context_payload()
    intelligence_ctx = build_intelligence_context_payload("BTC")
    symbol_rows = [
        {
            "symbol": symbol,
            "price": payload["price"],
            "change_24h_pct": payload["change_24h_pct"],
        }
        for symbol, payload in sorted(market_ctx["symbols"].items())
    ]
    agent_signal_context = (
        f"Regime={market_ctx['market_regime']}; "
        f"volatility_proxy={market_ctx['volatility_proxy']}; "
        f"trend={market_ctx['trend_momentum_summary']}"
    )
    boundary_ts = str(intelligence_ctx.get("timestamp") or _utc_now())
    context_boundary_hash = _canonical_hash(
        {
            "tournament_id": st.tournament_id,
            "round_id": active_round_id,
            "market_id": market_id,
            "latest_visible_candle_timestamp": boundary_ts,
            "allowed_actions": allowed,
        }
    )
    agent_decision_context = {
        "schema_version": "agent_arena.agent_decision_context.v1",
        "context_id": f"{st.tournament_id}:{active_round_id}:{market_id}",
        "market_context": {
            "observed_data": {
                "symbol": market["symbol"],
                "timeframe": "5m",
                "candle_timestamp": boundary_ts,
                "open": None,
                "high": None,
                "low": None,
                "close": intelligence_ctx.get("price") if intelligence_ctx.get("live_price") else None,
                "volume": None,
                "source_project": "demo_tournament_runtime",
                "source_path": "agent_arena.api.demo_tournament_routes._build_round_context",
                "source_row_index": st.tick_count,
                "data_quality_status": "demo_context_limited",
                "missing_fields": ["open", "high", "low", "volume", "rsi14", "macd", "ema20", "ema50", "atr14"],
            }
        },
        "technical_indicators": {
            "rsi14": {"value": None, "status": "unavailable", "source_field": "rsi14", "note": "Not present in demo tournament round context."},
            "macd_line": {"value": None, "status": "unavailable", "source_field": "macd_line", "note": "Not present in demo tournament round context."},
            "macd_signal": {"value": None, "status": "unavailable", "source_field": "macd_signal", "note": "Not present in demo tournament round context."},
            "macd_histogram": {"value": None, "status": "unavailable", "source_field": "macd_histogram", "note": "Not present in demo tournament round context."},
            "ema20": {"value": None, "status": "unavailable", "source_field": "ema20", "note": "Not present in demo tournament round context."},
            "ema50": {"value": None, "status": "unavailable", "source_field": "ema50", "note": "Not present in demo tournament round context."},
            "atr14": {"value": None, "status": "unavailable", "source_field": "atr14", "note": "Not present in demo tournament round context."},
            "volume_regime": {"value": None, "status": "unavailable", "source_field": "volume_regime", "note": "No rolling volume baseline is provided to demo agents."},
            "momentum_bias": {"value": intelligence_ctx.get("momentum_bias"), "status": "derived", "source_field": "intelligence_context.momentum_bias", "note": "Derived summary from read-only demo intelligence context."},
            "volatility_regime": {"value": intelligence_ctx.get("volatility_state"), "status": "derived", "source_field": "intelligence_context.volatility_state", "note": "Derived summary from read-only demo intelligence context."},
        },
        "regime": {
            "primary_regime": {"value": intelligence_ctx.get("market_regime"), "status": "derived", "source_field": "intelligence_context.market_regime", "note": "Derived summary from read-only demo intelligence context."},
            "trend_label": {"value": None, "status": "unavailable", "source_field": "trend_label", "note": "Not separately provided in demo tournament round context."},
            "range_label": {"value": None, "status": "unavailable", "source_field": "range_label", "note": "Not separately provided in demo tournament round context."},
            "volatility_label": {"value": intelligence_ctx.get("volatility_state"), "status": "derived", "source_field": "intelligence_context.volatility_state", "note": "Derived summary from read-only demo intelligence context."},
            "breakout_label": {"value": None, "status": "unavailable", "source_field": "breakout_label", "note": "Not separately provided in demo tournament round context."},
            "compression_label": {"value": None, "status": "unavailable", "source_field": "compression_label", "note": "Not separately provided in demo tournament round context."},
            "regime_confidence": {"value": None, "status": "unavailable", "source_field": "regime_confidence", "note": "Not provided in demo tournament round context."},
        },
        "allowed_actions": allowed,
        "confidence": {"value": None, "status": "unavailable", "source_field": "decision.confidence", "note": "Confidence is supplied by the agent after seeing this context."},
        "confidence_band": "unavailable",
        "risk_flags": [
            "demo_context_limited",
            "technical_indicators_unavailable",
            "paper_only_no_live_execution",
        ],
        "no_lookahead_boundary": {
            "latest_visible_candle_timestamp": boundary_ts,
            "replay_cutoff": boundary_ts,
            "timestamp_boundary": boundary_ts,
            "replay_window_id": st.tournament_id,
            "round_id": active_round_id,
            "forbidden_future_access": True,
            "context_boundary_hash": context_boundary_hash,
            "boundary_note": "Demo round context exposes only current bounded context; fixture outcomes are not included in agent_decision_context.",
        },
        "operator_metadata": {
            "operator_layer": "agent_decision_context",
            "runtime_surface": "demo_tournament_runtime",
            "paper_only": True,
            "live_execution_enabled": False,
        },
        "reviewer_note": "Evidence/transparency context only. It is not a profitability, alpha, production, or execution claim.",
    }

    ctx: dict[str, Any] = {
        "tournament_id": st.tournament_id,
        "round_id": active_round_id,
        "market_id": market_id,
        "market_type": market["type"],
        "market_description": market["description"],
        "market_symbol": market["symbol"],
        "prompt": prompt,
        "allowed_actions": allowed,
        "deadline_utc": "open — no deadline enforced in demo mode",
        "demo_fixture_hint": (
            "Fixtures cycle deterministically: UP 0.80 → DOWN 0.65 → UP 0.90 → "
            "DOWN 0.50 → UP 0.75 → DOWN 0.70 → UP 0.85 → DOWN 0.60 (repeating). "
            "This is demo only — real markets are non-deterministic."
        ),
        "scoring_summary": {
            "BUY_YES_or_OPEN_LONG":  {"UP": "+magnitude", "DOWN": "-magnitude×0.8"},
            "BUY_NO_or_OPEN_SHORT":  {"DOWN": "+magnitude", "UP": "-magnitude×0.8"},
            "HOLD_or_CLOSE":         {"any_direction": "+0.05"},
        },
        "risk_limits": {
            "max_decisions_per_round": 1,
            "no_live_trading": True,
            "no_custody": True,
            "no_wallets": True,
            "paper_only": True,
        },
        "required_response_schema": {
            "agent_id": "string — your registered agent_id",
            "round_id": active_round_id,
            "market_id": market_id,
            "action": f"one of: {', '.join(allowed)}",
            "confidence": "float 0.0–1.0",
            "reasoning": "string — brief explanation of your decision",
            "metadata": {
                "source": "string — your agent source identifier",
                "model": "string — model identifier (e.g. 'gpt-5.5')",
            },
        },
        "current_leaderboard_snapshot": leaderboard,
        "market_data_summary": {
            "symbols": symbol_rows,
            "market_regime": market_ctx["market_regime"],
            "volatility_proxy": market_ctx["volatility_proxy"],
            "trend_momentum_summary": market_ctx["trend_momentum_summary"],
            "data_freshness": market_ctx["data_freshness"],
            "source_labels": market_ctx["source_labels"],
            "fallback_demo": market_ctx["fallback_demo"],
        },
        "live_data_available": bool(market_ctx["source_labels"]["live_available"]),
        "agent_signal_context": agent_signal_context,
        "intelligence_context_summary": {
            "symbol": intelligence_ctx["symbol"],
            "pair": intelligence_ctx["pair"],
            "market_regime": intelligence_ctx["market_regime"],
            "momentum_bias": intelligence_ctx["momentum_bias"],
            "volatility_state": intelligence_ctx["volatility_state"],
            "risk_state": intelligence_ctx["risk_state"],
            "ai_summary": intelligence_ctx["ai_summary"],
            "live_price": intelligence_ctx["live_price"],
            "chart_demo": intelligence_ctx["chart_demo"],
            "source": intelligence_ctx["source"],
        },
        "agent_decision_context": agent_decision_context,
        "response_endpoint": "POST /external/decisions",
        "demo_mode": True,
    }
    ctx["local_hash"] = _canonical_hash({
        "tournament_id": ctx["tournament_id"],
        "round_id": ctx["round_id"],
        "market_id": ctx["market_id"],
    })
    ctx["proof_hash"] = ctx["local_hash"]
    return ctx


def _persist_agent_decision_request(ctx: dict[str, Any]) -> None:
    """Write the latest agent decision request artifact (Krok 120)."""
    request_id = f"req_{ctx['tournament_id']}_{ctx['round_id']}"
    artifact: dict[str, Any] = {
        "request_id": request_id,
        "created_at": _utc_now(),
        "round_context": ctx,
        "target_agent_type": "external_llm_agent",
        "response_endpoint": "/external/decisions",
        "demo_mode": True,
        "local_hash": _canonical_hash({
            "request_id": request_id,
            "tournament_id": ctx["tournament_id"],
            "round_id": ctx["round_id"],
        }),
    }
    DEMO_AGENT_REQUEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEMO_AGENT_REQUEST_PATH.write_text(
        json.dumps(artifact, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )


# ── Pydantic request/response models ─────────────────────────────────────────

class ExternalAgentRegisterRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    agent_id: str = Field(min_length=3, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    agent_type: str = Field(default="external_llm_agent", max_length=64)
    description: str = Field(default="", max_length=500)


class ExternalDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    agent_id: str = Field(min_length=3, max_length=128)
    round_id: str = Field(default="current_or_demo_round", max_length=128)
    market_id: str = Field(default="btc_5m_demo", max_length=128)
    action: str = Field(min_length=2, max_length=32)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    reasoning: str = Field(default="", max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)


# ── Router ────────────────────────────────────────────────────────────────────

router = APIRouter(tags=["demo-tournament"])


@router.post("/external/agents/register")
def register_external_agent(payload: ExternalAgentRegisterRequest) -> dict[str, Any]:
    try:
        validate_agent_id(payload.agent_id, field_name="agent_id")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    st = _store()
    if payload.agent_id in st.agents:
        existing = st.agents[payload.agent_id]
        return {
            "status": "already_registered",
            "agent_id": existing.agent_id,
            "display_name": existing.display_name,
            "registered_at": existing.registered_at,
            "message": "Agent already registered. Existing record returned.",
        }
    row = _AgentRow(
        agent_id=payload.agent_id,
        display_name=payload.display_name,
        agent_type=payload.agent_type,
        description=payload.description,
        registered_at=_utc_now(),
    )
    st.agents[payload.agent_id] = row
    log_activity_event(
        event_type="agent_registered",
        agent_id=row.agent_id,
        label=f"{row.display_name} registered to demo arena.",
        details={
            "agent_type": row.agent_type,
            "tournament_id": st.tournament_id,
            "round_id": _round_id(st.tick_count + 1),
        },
    )
    _persist_state(st)
    return {
        "status": "registered",
        "agent_id": row.agent_id,
        "display_name": row.display_name,
        "registered_at": row.registered_at,
        "tournament_id": st.tournament_id,
        "active_round_id": _round_id(st.tick_count + 1),
        "demo_mode": True,
        "safety_note": "Paper/demo only. No real funds. No live execution.",
    }


@router.post("/external/decisions")
def submit_external_decision(payload: ExternalDecisionRequest) -> dict[str, Any]:
    try:
        validate_agent_id(payload.agent_id, field_name="agent_id")
    except ValueError as exc:
        return {
            "accepted": False,
            "rejection_reason": str(exc),
            "agent_id": payload.agent_id,
        }
    st = _store()
    if payload.agent_id not in st.agents:
        return {
            "accepted": False,
            "rejection_reason": f"agent_id not registered: {payload.agent_id}. Call POST /external/agents/register first.",
            "agent_id": payload.agent_id,
        }
    action = payload.action.upper()
    if action not in ALLOWED_ACTIONS:
        return {
            "accepted": False,
            "rejection_reason": f"action '{payload.action}' not allowed. Allowed: {sorted(ALLOWED_ACTIONS)}",
            "agent_id": payload.agent_id,
        }

    active_round_id = _round_id(st.tick_count + 1)
    decision_id = f"dec_{payload.agent_id}_{uuid.uuid4().hex[:8]}"
    decision_payload = payload.action.upper()
    decision_hash_input = {
        "decision_id": decision_id,
        "agent_id": payload.agent_id,
        "round_id": active_round_id,
        "market_id": payload.market_id,
        "action": action,
        "confidence": payload.confidence,
    }
    local_hash = _canonical_hash(decision_hash_input)

    record: dict[str, Any] = {
        "decision_id": decision_id,
        "agent_id": payload.agent_id,
        "round_id": active_round_id,
        "market_id": payload.market_id,
        "action": action,
        "confidence": payload.confidence,
        "reasoning": payload.reasoning,
        "metadata": payload.metadata,
        "local_hash": local_hash,
        "submitted_at": _utc_now(),
        "status": "pending",
    }

    # Remove any prior pending decision for this agent+round (idempotent re-submit)
    st.pending_decisions = [
        d for d in st.pending_decisions
        if not (d["agent_id"] == payload.agent_id and d["round_id"] == active_round_id)
    ]
    st.pending_decisions.append(record)
    st.agents[payload.agent_id].last_action = action
    intelligence = build_intelligence_context_payload("BTC")
    log_activity_event(
        event_type="decision_submitted",
        agent_id=payload.agent_id,
        label=f"{st.agents[payload.agent_id].display_name} submitted {action}",
        details={
            "action": action,
            "confidence": payload.confidence,
            "symbol": intelligence.get("pair", "BTC/USD"),
            "round_id": active_round_id,
            "regime": intelligence.get("market_regime_v2") or intelligence.get("market_regime"),
            "alignment": ((intelligence.get("cross_timeframe_alignment") or {}).get("alignment_state")),
            "metadata": payload.metadata if isinstance(payload.metadata, dict) else {},
            "source": (payload.metadata or {}).get("source"),
            "profile": (payload.metadata or {}).get("profile"),
        },
    )
    _persist_state(st)

    return {
        "accepted": True,
        "decision_id": decision_id,
        "agent_id": payload.agent_id,
        "round_id": active_round_id,
        "action": action,
        "local_hash": local_hash,
        "current_round_id": active_round_id,
        "demo_mode": True,
        "message": "Decision accepted. Call POST /arena/demo-tournament/tick to evaluate.",
    }


@router.post("/arena/demo-tournament/tick")
def demo_tournament_tick() -> dict[str, Any]:
    """Evaluate all pending decisions, score them deterministically, advance the round."""
    st = _store()
    if not st.pending_decisions:
        return {
            "status": "no_decisions",
            "tick_count": st.tick_count,
            "active_round_id": _round_id(st.tick_count + 1),
            "message": "No pending decisions to evaluate. Submit decisions first.",
        }

    evaluated_round_id = _round_id(st.tick_count + 1)
    fixture_index = st.tick_count % len(_DEMO_ROUND_FIXTURES)
    fixture = _DEMO_ROUND_FIXTURES[fixture_index]
    direction = fixture["direction"]
    magnitude = float(fixture["magnitude"])

    evaluated: list[dict[str, Any]] = []
    for dec in st.pending_decisions:
        agent_id = dec["agent_id"]
        action = dec["action"]
        score_delta = _score_action(action, direction, magnitude)
        correct = _correct_direction(action, direction)
        reason = _score_reason(action, direction, magnitude, score_delta)
        if agent_id in st.agents:
            st.agents[agent_id].cumulative_score += score_delta
            st.agents[agent_id].decision_count += 1
        result_record: dict[str, Any] = {
            **dec,
            "round_id": evaluated_round_id,
            "status": "evaluated",
            "fixture_direction": direction,
            "fixture_magnitude": magnitude,
            "score_delta": score_delta,
            "correct_direction": correct,
            "reason": reason,
            "evaluated_at": _utc_now(),
        }
        evaluated.append(result_record)
        st.decision_history.append(result_record)

    st.pending_decisions = []
    st.tick_count += 1

    leaderboard = _build_leaderboard(st.agents)
    # Per-agent scoring breakdown for round history (Krok 125)
    agent_breakdown = [
        {
            "agent_id": r["agent_id"],
            "action": r["action"],
            "fixture_direction": direction,
            "fixture_magnitude": magnitude,
            "score_delta": r["score_delta"],
            "correct_direction": r["correct_direction"],
            "reason": r["reason"],
        }
        for r in evaluated
    ]
    now = _utc_now()
    round_hash = _canonical_hash({
        "evaluated_round_id": evaluated_round_id,
        "fixture": fixture,
        "agent_breakdown": agent_breakdown,
    })
    tick_record: dict[str, Any] = {
        "tick": st.tick_count,
        "evaluated_round_id": evaluated_round_id,
        "decisions_evaluated": len(evaluated),
        "fixture": fixture,
        "agent_breakdown": agent_breakdown,
        "leaderboard": leaderboard,
        "round_hash": round_hash,
        "evaluated_at": now,
    }
    st.tick_history.append(tick_record)
    log_activity_event(
        event_type="round_evaluated",
        label=f"Round {evaluated_round_id} evaluated with {len(evaluated)} decision(s).",
        details={
            "round_id": evaluated_round_id,
            "decisions_evaluated": len(evaluated),
            "fixture_direction": direction,
            "fixture_magnitude": magnitude,
        },
    )
    top_row = leaderboard[0] if leaderboard else None
    log_activity_event(
        event_type="leaderboard_updated",
        agent_id=(top_row or {}).get("agent_id"),
        label="Leaderboard updated after round evaluation.",
        details={
            "round_id": evaluated_round_id,
            "leaderboard_rows": len(leaderboard),
            "top_agent_id": (top_row or {}).get("agent_id"),
            "top_score": (top_row or {}).get("cumulative_score"),
        },
    )
    _persist_state(st)
    _persist_agent_decision_request(_build_round_context(st))

    return {
        "status": "ok",
        "tick": st.tick_count,
        "evaluated_round_id": evaluated_round_id,
        "next_round_id": _round_id(st.tick_count + 1),
        "decisions_evaluated": len(evaluated),
        "fixture": {"direction": direction, "magnitude": magnitude},
        "evaluated": evaluated,
        "leaderboard": leaderboard,
        "demo_mode": True,
    }


@router.get("/external/round-context")
def get_round_context() -> dict[str, Any]:
    """Return machine-readable current round context for external agents (Krok 119/120)."""
    st = _store()
    ctx = _build_round_context(st)
    log_activity_event(
        event_type="context_requested",
        label=f"External round context requested for {ctx['round_id']}.",
        details={
            "round_id": ctx["round_id"],
            "market_id": ctx["market_id"],
            "tournament_id": st.tournament_id,
        },
    )
    _persist_agent_decision_request(ctx)
    return ctx


@router.get("/data/market-context")
def get_market_context() -> dict[str, Any]:
    """Read-only market context for frontend/agents; safe fallback when live API fails."""
    return build_market_context_payload()


@router.get("/data/intelligence-context")
def get_intelligence_context(
    symbol: str = Query(default="BTC"),
    timeframe: str = Query(default="24H"),
) -> dict[str, Any]:
    """Symbol-specific market intelligence context for ANVIANTA Intelligence layer."""
    try:
        return build_intelligence_context_payload(symbol=symbol, timeframe=timeframe)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/data/intelligence-chart")
def get_intelligence_chart(
    symbol: str = Query(default="BTC"),
    timeframe: str = Query(default="24H"),
) -> dict[str, Any]:
    """Read-only historical chart context for intelligence terminal."""
    try:
        return build_intelligence_chart_payload(symbol=symbol, timeframe=timeframe)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/arena/demo-tournament/state")
def get_demo_tournament_state() -> dict[str, Any]:
    st = _store()
    return _state_snapshot(st)


@router.get("/arena/activity")
def get_arena_activity() -> dict[str, Any]:
    return list_activity_events()


@router.delete("/arena/demo-tournament/reset")
def reset_demo_tournament() -> dict[str, Any]:
    reset_demo_tournament_store()
    if DEMO_TOURNAMENT_STATE_PATH.exists():
        DEMO_TOURNAMENT_STATE_PATH.unlink()
    if DEMO_AGENT_REQUEST_PATH.exists():
        DEMO_AGENT_REQUEST_PATH.unlink()
    return {"status": "reset", "message": "Demo tournament state cleared."}


# ── Krok 123: Seed demo agents ────────────────────────────────────────────────

@router.post("/arena/demo-tournament/seed-agents")
def seed_demo_agents() -> dict[str, Any]:
    """Seed built-in demo agents without overwriting existing external agents."""
    st = _store()
    seeded: list[str] = []
    skipped: list[str] = []
    for profile in DEMO_AGENT_PROFILES:
        aid = profile["agent_id"]
        if aid in st.agents:
            skipped.append(aid)
            continue
        row = _AgentRow(
            agent_id=aid,
            display_name=profile["display_name"],
            agent_type=profile["agent_type"],
            strategy_profile=profile["strategy_profile"],
            risk_style=profile["risk_style"],
            description=profile["description"],
            registered_at=_utc_now(),
        )
        st.agents[aid] = row
        seeded.append(aid)
    _persist_state(st)
    return {
        "status": "ok",
        "seeded": seeded,
        "skipped": skipped,
        "total_agents": len(st.agents),
        "demo_mode": True,
        "message": f"Seeded {len(seeded)} demo agent(s). {len(skipped)} already existed.",
    }


# ── Krok 124: Auto-decide for demo agents ────────────────────────────────────

@router.post("/arena/demo-tournament/auto-decide")
def auto_decide_demo_agents() -> dict[str, Any]:
    """Create deterministic decisions for seeded demo agents lacking one this round."""
    st = _store()
    active_round_id = _round_id(st.tick_count + 1)
    fixture_index = st.tick_count % len(_DEMO_ROUND_FIXTURES)
    fixture = _DEMO_ROUND_FIXTURES[fixture_index]
    direction = fixture["direction"]
    magnitude = float(fixture["magnitude"])

    # Collect agent IDs that already have a pending decision this round
    already_decided: set[str] = {
        d["agent_id"] for d in st.pending_decisions if d["round_id"] == active_round_id
    }

    created: list[dict[str, Any]] = []
    skipped: list[str] = []

    for agent_id, row in st.agents.items():
        # Only auto-decide built-in demo agents
        if agent_id not in DEMO_AGENT_IDS:
            skipped.append(agent_id)
            continue
        if agent_id in already_decided:
            skipped.append(agent_id)
            continue

        strategy = row.strategy_profile
        if not strategy and agent_id in DEMO_AGENT_IDS:
            strategy = next(
                (p["strategy_profile"] for p in DEMO_AGENT_PROFILES if p["agent_id"] == agent_id),
                "",
            )
        action = _auto_decide_action(strategy, direction, magnitude)
        decision_id = f"auto_{agent_id}_{uuid.uuid4().hex[:8]}"
        local_hash = _canonical_hash({
            "decision_id": decision_id,
            "agent_id": agent_id,
            "round_id": active_round_id,
            "action": action,
        })
        record: dict[str, Any] = {
            "decision_id": decision_id,
            "agent_id": agent_id,
            "round_id": active_round_id,
            "market_id": "btc_5m_demo",
            "action": action,
            "confidence": 0.7,
            "reasoning": f"Auto-decided by {row.strategy_profile} strategy.",
            "metadata": {"source": "auto_decide", "strategy": row.strategy_profile},
            "local_hash": local_hash,
            "submitted_at": _utc_now(),
            "status": "pending",
            "auto_decided": True,
        }
        st.pending_decisions.append(record)
        st.agents[agent_id].last_action = action
        created.append({"agent_id": agent_id, "action": action, "decision_id": decision_id})

    _persist_state(st)
    return {
        "status": "ok",
        "round_id": active_round_id,
        "fixture_hint": {"direction": direction, "magnitude": magnitude},
        "created_decisions": created,
        "skipped_agents": skipped,
        "local_hash": _canonical_hash({
            "round_id": active_round_id,
            "created": [c["decision_id"] for c in created],
        }),
        "demo_mode": True,
    }
