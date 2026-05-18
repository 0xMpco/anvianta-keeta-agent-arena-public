from __future__ import annotations

from dataclasses import dataclass

from agent_arena.identity.exceptions import (
    AgentKeyOwnershipMismatchError,
    LegacyUnsignedExternalNotAllowedError,
    MissingSignatureError,
)
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.identity.verification import verify_signed_decision_payload
from agent_arena.security.agent_id import validate_agent_id


@dataclass(frozen=True)
class IntakeTrustResult:
    verified: bool
    verification_mode: str


def verify_decision_intake_trust_boundary(
    *,
    decision_payload: dict[str, object],
    registry: PublicKeyRegistry,
    allow_legacy_unsigned_demo_only: bool,
    external_mode: bool,
) -> IntakeTrustResult:
    agent_id = validate_agent_id(str(decision_payload.get("agent_id") or ""), field_name="decision.agent_id")
    algorithm = str(decision_payload.get("signing_algorithm") or "")

    if external_mode and algorithm == "LEGACY_UNSIGNED_DEMO_ONLY":
        raise LegacyUnsignedExternalNotAllowedError(
            "Legacy unsigned decision is not allowed in external mode. Signed ED25519 decisions are required."
        )

    if algorithm == "ED25519":
        public_key_id = decision_payload.get("public_key_id")
        if not isinstance(public_key_id, str) or not public_key_id:
            raise MissingSignatureError("Missing public_key_id for ED25519 decision.")
        registry_entry = registry.lookup(public_key_id)
        if registry_entry is not None and registry_entry.agent_id != agent_id:
            raise AgentKeyOwnershipMismatchError(
                f"agent_id/public_key ownership mismatch: decision.agent_id={agent_id} key.agent_id={registry_entry.agent_id}"
            )

    result = verify_signed_decision_payload(
        decision_payload=decision_payload,
        registry=registry,
        allow_legacy_unsigned_demo_only=allow_legacy_unsigned_demo_only,
    )
    return IntakeTrustResult(verified=result.verified, verification_mode=result.verification_mode)
