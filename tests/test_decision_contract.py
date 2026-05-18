from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from agent_arena.contracts.agent_decision import AgentDecisionV1


def sample_decision(**overrides):
    data = {
        "schema_version": "agent_arena.agent_decision.v1",
        "agent_id": "sample_agent_v1",
        "context_id": "ctx_1234567890abcdef",
        "action": "LONG",
        "confidence": 0.72,
        "target_exposure": 0.35,
        "stop_loss_pct": 0.015,
        "take_profit_pct": 0.03,
        "reasoning": "Trend and volatility context support a small long paper exposure.",
        "feature_refs_used": ["canonical_trend_label", "trend_stack_15_60_240", "atr_pct_14"],
        "created_at": datetime.now(UTC).isoformat(),
        "payload_hash": "a" * 64,
        "signature": "b" * 64,
        "public_key_id": "sample-key",
        "signing_algorithm": "ED25519",
        "sdk_version": "0.1.0",
    }
    data.update(overrides)
    return data


def test_agent_decision_accepts_valid_sample_decision() -> None:
    decision = AgentDecisionV1.model_validate(sample_decision())
    assert decision.action == "LONG"
    assert decision.target_exposure > 0


@pytest.mark.parametrize(
    "overrides",
    [
        {"action": "HOLD"},
        {"confidence": 1.2},
        {"target_exposure": 1.5},
        {"action": "LONG", "target_exposure": 0},
        {"action": "SHORT", "target_exposure": 0.2},
        {"action": "NO_TRADE", "target_exposure": 0.2},
        {"signing_algorithm": "ED25519", "signature": None},
        {"signing_algorithm": "UNSUPPORTED_V0"},
    ],
)
def test_agent_decision_rejects_invalid_action_confidence_or_exposure(overrides) -> None:
    with pytest.raises(ValidationError):
        AgentDecisionV1.model_validate(sample_decision(**overrides))
