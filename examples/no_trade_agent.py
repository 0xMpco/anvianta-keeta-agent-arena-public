from __future__ import annotations

import json

from agent_arena.sdk.client import ArenaClient


def run() -> dict:
    client = ArenaClient()
    client.validate_local_setup()
    context = client.get_latest_context()
    decision = client.build_decision(
        agent_id="sdk_no_trade_agent",
        context_id=context.context_id,
        action="NO_TRADE",
        confidence=0.9,
        target_exposure=0.0,
        reasoning="SDK alpha no-trade example: no directional edge.",
        feature_refs_used=["canonical_primary_regime", "mtf_context_quality"],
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

