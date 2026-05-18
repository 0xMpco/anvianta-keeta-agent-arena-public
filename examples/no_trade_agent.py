from __future__ import annotations

import json

from agent_arena.kernel.demo_agent_policies import policy_for_agent
from agent_arena.sdk.client import ArenaClient


def run() -> dict:
    client = ArenaClient()
    client.validate_local_setup()
    context = client.get_latest_context()
    spec = policy_for_agent("sdk_no_trade_agent", context)
    decision = client.build_decision(
        agent_id="sdk_no_trade_agent",
        context_id=context.context_id,
        action=spec.action,
        confidence=spec.confidence,
        target_exposure=spec.target_exposure,
        reasoning=spec.reasoning,
        feature_refs_used=spec.feature_refs_used,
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
