from __future__ import annotations

from datetime import UTC, datetime

from agent_arena.sdk.signing import decision_payload_hash


def _payload() -> dict[str, object]:
    return {
        "schema_version": "agent_arena.agent_decision.v1",
        "agent_id": "hash_agent",
        "context_id": "ctx_1234567890abcdef1234",
        "action": "LONG",
        "confidence": 0.7,
        "target_exposure": 0.2,
        "reasoning": "Consistent directional setup.",
        "feature_refs_used": ["canonical_trend_label"],
        "created_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "payload_hash": "sha256:placeholder",
        "signature": "sig-placeholder",
        "public_key_id": "pk-test",
        "signing_algorithm": "ED25519",
    }


def test_canonical_hash_stable_for_identical_decisions() -> None:
    payload_a = _payload()
    payload_b = dict(payload_a)
    assert decision_payload_hash(payload_a) == decision_payload_hash(payload_b)


def test_canonical_hash_changes_when_payload_changes() -> None:
    payload_a = _payload()
    payload_b = dict(payload_a)
    payload_b["confidence"] = 0.71
    assert decision_payload_hash(payload_a) != decision_payload_hash(payload_b)


def test_hash_excludes_signature_placeholders() -> None:
    payload_a = _payload()
    payload_b = dict(payload_a)
    payload_b["signature"] = "different-signature"
    payload_b["payload_hash"] = "different-payload-hash"
    payload_b["signing_algorithm"] = "ED25519"
    assert decision_payload_hash(payload_a) == decision_payload_hash(payload_b)


def test_hash_changes_when_public_key_id_changes() -> None:
    payload_a = _payload()
    payload_b = dict(payload_a)
    payload_b["public_key_id"] = "another-key"
    assert decision_payload_hash(payload_a) != decision_payload_hash(payload_b)
