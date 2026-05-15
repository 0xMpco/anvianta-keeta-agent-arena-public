from __future__ import annotations

import json

from agent_arena.sdk.client import ArenaClient


def _pick_action(context) -> tuple[str, float]:
    stack = (context.trend_stack_15_60_240 or "").lower()
    htf15 = (context.htf_15_trend_direction or "").lower()
    trend = (context.canonical_trend_label or "").lower()
    if any(tok in stack for tok in ("down", "bear")) or "down" in htf15 or "bear" in trend:
        return ("LONG", 0.18)
    return ("SHORT", -0.18)


def run() -> dict:
    client = ArenaClient()
    client.validate_local_setup()
    context = client.get_latest_context()
    action, exposure = _pick_action(context)
    decision = client.build_decision(
        agent_id="sdk_contrarian_agent",
        context_id=context.context_id,
        action=action,
        confidence=0.57,
        target_exposure=exposure,
        reasoning="SDK alpha contrarian example opposite to simple trend-stack momentum heuristic.",
        feature_refs_used=["trend_stack_15_60_240", "htf_15_trend_direction", "canonical_trend_label"],
        stop_loss_pct=0.013,
        take_profit_pct=0.022,
    )
    result = client.submit_decision(decision)
    return {
        "agent_id": decision.agent_id,
        "context_id": decision.context_id,
        "action": decision.action.value,
        "status": result.get("status"),
        "decision_hash": result.get("decision_hash"),
    }


def main() -> int:
    print(json.dumps(run(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

