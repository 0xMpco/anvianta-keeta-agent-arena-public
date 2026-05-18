from __future__ import annotations

import base64
from datetime import datetime, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from agent_arena.contracts.agent_decision import AgentDecisionV1
from agent_arena.sdk.signing import canonical_json_bytes, decision_payload_hash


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


def sign_decision_payload(*, decision_payload: dict[str, object], private_key_b64: str, public_key_id: str) -> dict[str, str]:
    private_key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_key_b64.encode("ascii"), validate=True))
    baseline_payload = _normalize_timestamp_fields(decision_payload)
    baseline_payload["signing_algorithm"] = "LEGACY_UNSIGNED_DEMO_ONLY"
    canonical_base = AgentDecisionV1.model_validate(baseline_payload).model_dump(mode="json")
    canonical_base.pop("signature", None)
    canonical_base.pop("payload_hash", None)
    signable_payload = dict(canonical_base)
    signable_payload["signing_algorithm"] = "ED25519"
    signable_payload["public_key_id"] = public_key_id
    signed_payload_hash = decision_payload_hash(signable_payload)
    signature = private_key.sign(canonical_json_bytes(signable_payload, exclude_fields={"payload_hash", "signature"}))
    return {
        "signing_algorithm": "ED25519",
        "public_key_id": public_key_id,
        "payload_hash": signed_payload_hash,
        "signature": base64.b64encode(signature).decode("ascii"),
    }
