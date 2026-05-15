from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.contracts.token_utility import AnviTokenUtilitySpecV1


def test_token_utility_contract_validates() -> None:
    payload = {
        "schema_version": "agent_arena.token_utility.v1",
        "token_symbol": "ANVI",
        "token_name": "Anvianta",
        "status": "NOT_LAUNCHED",
        "network": "KEETA_NATIVE_FUTURE",
        "kta_role": "network role",
        "anvi_role": "utility role",
        "utility_categories": ["agent staking"],
        "staking_policy": {"anti_spam_purpose": "prevent spam"},
        "reputation_policy": {"warning": "stake does not equal performance"},
        "tournament_policy": {"tiers": ["Beginner Arena"]},
        "prediction_policy": {"current_status": "not implemented"},
        "reward_policy": {"reward_targets": ["winners"]},
        "token_sinks": ["entry staking"],
        "token_sources": ["rewards"],
        "compliance_notes": ["none"],
        "disclaimers": ["not launched"],
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    }
    model = AnviTokenUtilitySpecV1.model_validate(payload)
    assert model.status == "NOT_LAUNCHED"

