from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from agent_arena.contracts.agent_decision import AgentAction, AgentDecisionV1
from agent_arena.contracts.agent_decision_context import build_agent_decision_context
from agent_arena.contracts.market_context import MarketContextV1
from agent_arena.identity.exceptions import IdentityError
from agent_arena.identity.intake_verifier import verify_decision_intake_trust_boundary
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.security.agent_id import validate_agent_id
from agent_arena.sdk.signing import decision_payload_hash
from agent_arena.storage.jsonl_store import append_jsonl, read_jsonl


FORBIDDEN_DECISION_FIELDS_EXACT = {
    "broker_order_id",
    "order_id",
    "exec_id",
    "provider_order_id",
    "wallet",
    "wallet_balance",
    "private_key",
    "api_key",
    "secret",
    "account_balance",
    "account_equity",
    "live_execution",
    "exchange_order_id",
}

FORBIDDEN_DECISION_FIELD_FRAGMENTS = (
    "broker",
    "wallet",
    "private_key",
    "api_key",
    "secret",
    "live_",
    "execution_id",
    "exchange_order",
)


def _forbidden_field_paths(payload: Mapping[str, Any], prefix: str = "") -> list[str]:
    blocked: list[str] = []
    for key, value in payload.items():
        key_text = str(key)
        lowered = key_text.lower()
        dotted = f"{prefix}.{key_text}" if prefix else key_text
        if lowered in FORBIDDEN_DECISION_FIELDS_EXACT or any(fragment in lowered for fragment in FORBIDDEN_DECISION_FIELD_FRAGMENTS):
            blocked.append(dotted)
        if isinstance(value, Mapping):
            blocked.extend(_forbidden_field_paths(value, dotted))
        elif isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
            for idx, item in enumerate(value):
                if isinstance(item, Mapping):
                    blocked.extend(_forbidden_field_paths(item, f"{dotted}[{idx}]"))
    return blocked


def load_context_index(path: Path) -> dict[str, MarketContextV1]:
    rows = read_jsonl(path)
    contexts = [MarketContextV1.model_validate(row) for row in rows]
    return {context.context_id: context for context in contexts}


def _reasoning_valid(decision: AgentDecisionV1) -> bool:
    text = decision.reasoning.strip()
    if decision.action in {AgentAction.LONG, AgentAction.SHORT, AgentAction.CLOSE}:
        return len(text) >= 8
    return len(text) >= 1


class DecisionIntakeError(ValueError):
    pass


class DecisionIntake:
    def __init__(
        self,
        *,
        context_fixture_path: Path,
        decisions_output_path: Path,
        public_key_registry_path: Path | None = None,
        allow_legacy_unsigned_demo_only: bool = True,
    ) -> None:
        self.context_fixture_path = context_fixture_path
        self.decisions_output_path = decisions_output_path
        self.context_index = load_context_index(context_fixture_path)
        self.public_key_registry = PublicKeyRegistry(
            public_key_registry_path
            or Path(__file__).resolve().parents[2] / "runtime" / "identity" / "public_key_registry_v1.json"
        )
        self.allow_legacy_unsigned_demo_only = allow_legacy_unsigned_demo_only

    def _validate_raw_payload(self, payload: Mapping[str, Any]) -> None:
        blocked = _forbidden_field_paths(payload)
        if blocked:
            raise DecisionIntakeError(f"Forbidden decision fields: {', '.join(sorted(blocked))}")
        agent_id = payload.get("agent_id")
        if not isinstance(agent_id, str):
            raise DecisionIntakeError("agent_id must be a string")
        try:
            validate_agent_id(agent_id, field_name="decision.agent_id")
        except ValueError as exc:
            raise DecisionIntakeError(str(exc)) from exc

    def submit(self, raw_payload: Mapping[str, Any], *, external_mode: bool = False) -> dict[str, Any]:
        self._validate_raw_payload(raw_payload)
        try:
            decision = AgentDecisionV1.model_validate(dict(raw_payload))
        except ValidationError as exc:
            raise DecisionIntakeError(str(exc)) from exc

        if decision.context_id not in self.context_index:
            raise DecisionIntakeError(f"Unknown context_id: {decision.context_id}")
        source_context = self.context_index[decision.context_id]
        if not _reasoning_valid(decision):
            raise DecisionIntakeError("Directional decisions require reasoning length >= 8 characters.")

        decision_payload = decision.model_dump(mode="json")
        try:
            verification = verify_decision_intake_trust_boundary(
                decision_payload=decision_payload,
                registry=self.public_key_registry,
                allow_legacy_unsigned_demo_only=self.allow_legacy_unsigned_demo_only,
                external_mode=external_mode,
            )
        except IdentityError as exc:
            raise DecisionIntakeError(str(exc)) from exc
        canonical_hash = decision_payload_hash(decision_payload)
        stored_decision = decision.model_copy(update={"payload_hash": canonical_hash})
        now = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        record = {
            "record_version": "agent_arena.decision_record.v1",
            "ingested_at": now,
            "verification_mode": verification.verification_mode,
            "decision": stored_decision.model_dump(mode="json"),
            "agent_decision_context": build_agent_decision_context(
                source_context,
                round_id=decision.context_id,
                replay_window_id=str(self.context_fixture_path.name),
                allowed_actions=[action.value for action in AgentAction],
                confidence=decision.confidence,
                operator_metadata={
                    "runtime_surface": "decision_intake",
                    "decision_payload_hash": canonical_hash,
                    "context_fixture_path": str(self.context_fixture_path),
                },
            ).model_dump(mode="json"),
        }
        append_jsonl(self.decisions_output_path, record)
        return record
