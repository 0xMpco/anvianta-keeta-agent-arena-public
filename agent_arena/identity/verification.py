from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime, timezone

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import ValidationError

from agent_arena.contracts.agent_decision import AgentDecisionV1
from agent_arena.identity.exceptions import (
    MalformedSignatureError,
    MissingSignatureError,
    RegistryKeyNotFoundError,
    SignatureVerificationError,
    UnsupportedSigningAlgorithmError,
)
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.sdk.signing import canonical_json_bytes, decision_payload_hash


@dataclass(frozen=True)
class VerificationResult:
    verified: bool
    verification_mode: str


def _normalize_timestamp_fields(payload: dict[str, object]) -> dict[str, object]:
    normalized = dict(payload)
    for key in ("created_at", "decision_timestamp", "generated_at"):
        value = normalized.get(key)
        if not isinstance(value, str):
            continue
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            continue
        if dt.tzinfo is not None:
            normalized[key] = dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    return normalized


def verify_signed_decision_payload(
    *,
    decision_payload: dict[str, object],
    registry: PublicKeyRegistry,
    allow_legacy_unsigned_demo_only: bool,
) -> VerificationResult:
    algorithm = str(decision_payload.get("signing_algorithm") or "")
    if algorithm == "LEGACY_UNSIGNED_DEMO_ONLY":
        if allow_legacy_unsigned_demo_only:
            return VerificationResult(verified=False, verification_mode="legacy_unsigned_demo_only")
        raise MissingSignatureError("Legacy unsigned decision is disabled.")

    if algorithm != "ED25519":
        raise UnsupportedSigningAlgorithmError(f"Unsupported signing algorithm: {algorithm or '<missing>'}")

    signature = decision_payload.get("signature")
    public_key_id = decision_payload.get("public_key_id")
    if not signature or not public_key_id:
        raise MissingSignatureError("Missing signature or public_key_id.")

    if not isinstance(signature, str) or not isinstance(public_key_id, str):
        raise MalformedSignatureError("Signature envelope must use string fields.")

    registry_entry = registry.lookup(public_key_id)
    if registry_entry is None:
        raise RegistryKeyNotFoundError(f"Unknown public_key_id: {public_key_id}")

    normalized_payload = _normalize_timestamp_fields(decision_payload)
    try:
        canonical_payload = AgentDecisionV1.model_validate(normalized_payload).model_dump(mode="json")
    except ValidationError as exc:
        raise MalformedSignatureError(f"Malformed signed payload: {exc}") from exc
    expected_hash = decision_payload_hash(canonical_payload)
    payload_hash = canonical_payload.get("payload_hash")
    if expected_hash != payload_hash:
        raise SignatureVerificationError("payload_hash mismatch for canonical payload.")

    try:
        public_key = Ed25519PublicKey.from_public_bytes(base64.b64decode(registry_entry.public_key.encode("ascii"), validate=True))
        signature_bytes = base64.b64decode(signature.encode("ascii"), validate=True)
    except Exception as exc:
        raise MalformedSignatureError(f"Malformed key/signature encoding: {exc}") from exc

    if len(signature_bytes) != 64:
        raise MalformedSignatureError("Malformed signature length; expected 64-byte Ed25519 signature.")

    try:
        public_key.verify(signature_bytes, canonical_json_bytes(canonical_payload, exclude_fields={"payload_hash", "signature"}))
    except InvalidSignature as exc:
        raise SignatureVerificationError("Invalid Ed25519 signature.") from exc

    return VerificationResult(verified=True, verification_mode="ed25519")
