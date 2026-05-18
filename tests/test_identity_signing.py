from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from agent_arena.identity.ed25519_keys import generate_ed25519_keypair
from agent_arena.identity.exceptions import (
    AgentKeyOwnershipMismatchError,
    LegacyUnsignedExternalNotAllowedError,
    MalformedSignatureError,
    MissingSignatureError,
    RegistryKeyNotFoundError,
    SignatureVerificationError,
)
from agent_arena.identity.intake_verifier import verify_decision_intake_trust_boundary
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.identity.signing import sign_decision_payload
from agent_arena.identity.verification import verify_signed_decision_payload
from agent_arena.sdk.signing import canonical_json_bytes


def _decision_payload() -> dict[str, object]:
    return {
        "schema_version": "agent_arena.agent_decision.v1",
        "agent_id": "agent_sig_test",
        "context_id": "ctx_1234567890abcdef",
        "action": "LONG",
        "confidence": 0.73,
        "target_exposure": 0.25,
        "reasoning": "Replay-consistent long setup.",
        "feature_refs_used": ["canonical_trend_label"],
        "created_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
    }


def _registry_with_key(tmp_path: Path, *, public_key_id: str = "pk-ed25519-1") -> tuple[PublicKeyRegistry, dict[str, str]]:
    keys = generate_ed25519_keypair()
    registry = PublicKeyRegistry(tmp_path / "registry.json")
    registry.register(agent_id="agent_sig_test", public_key_id=public_key_id, public_key=keys["public_key"])
    return registry, keys


def test_valid_signature_pass(tmp_path: Path) -> None:
    registry, keys = _registry_with_key(tmp_path)
    payload = _decision_payload()
    payload.update(sign_decision_payload(decision_payload=payload, private_key_b64=keys["private_key"], public_key_id="pk-ed25519-1"))
    result = verify_signed_decision_payload(decision_payload=payload, registry=registry, allow_legacy_unsigned_demo_only=False)
    assert result.verified is True


def test_modified_payload_fail(tmp_path: Path) -> None:
    registry, keys = _registry_with_key(tmp_path)
    payload = _decision_payload()
    payload.update(sign_decision_payload(decision_payload=payload, private_key_b64=keys["private_key"], public_key_id="pk-ed25519-1"))
    payload["confidence"] = 0.74
    with pytest.raises(SignatureVerificationError):
        verify_signed_decision_payload(decision_payload=payload, registry=registry, allow_legacy_unsigned_demo_only=False)


def test_wrong_key_fail(tmp_path: Path) -> None:
    registry, keys_a = _registry_with_key(tmp_path, public_key_id="pk-a")
    keys_b = generate_ed25519_keypair()
    registry.register(agent_id="agent_sig_test", public_key_id="pk-b", public_key=keys_b["public_key"])
    payload = _decision_payload()
    payload.update(sign_decision_payload(decision_payload=payload, private_key_b64=keys_a["private_key"], public_key_id="pk-b"))
    with pytest.raises(SignatureVerificationError):
        verify_signed_decision_payload(decision_payload=payload, registry=registry, allow_legacy_unsigned_demo_only=False)


def test_unknown_key_fail(tmp_path: Path) -> None:
    _, keys = _registry_with_key(tmp_path)
    payload = _decision_payload()
    payload.update(sign_decision_payload(decision_payload=payload, private_key_b64=keys["private_key"], public_key_id="pk-unknown"))
    with pytest.raises(RegistryKeyNotFoundError):
        verify_signed_decision_payload(decision_payload=payload, registry=PublicKeyRegistry(tmp_path / "registry.json"), allow_legacy_unsigned_demo_only=False)


def test_malformed_signature_fail(tmp_path: Path) -> None:
    registry, keys = _registry_with_key(tmp_path)
    payload = _decision_payload()
    payload.update(sign_decision_payload(decision_payload=payload, private_key_b64=keys["private_key"], public_key_id="pk-ed25519-1"))
    payload["signature"] = "not-base64***"
    with pytest.raises(MalformedSignatureError):
        verify_signed_decision_payload(decision_payload=payload, registry=registry, allow_legacy_unsigned_demo_only=False)


def test_missing_signature_fail(tmp_path: Path) -> None:
    registry, _ = _registry_with_key(tmp_path)
    payload = _decision_payload()
    payload["signing_algorithm"] = "ED25519"
    payload["public_key_id"] = "pk-ed25519-1"
    with pytest.raises(MissingSignatureError):
        verify_signed_decision_payload(decision_payload=payload, registry=registry, allow_legacy_unsigned_demo_only=False)


def test_deterministic_signing_reproducibility(tmp_path: Path) -> None:
    _, keys = _registry_with_key(tmp_path)
    payload = _decision_payload()
    env_a = sign_decision_payload(decision_payload=payload, private_key_b64=keys["private_key"], public_key_id="pk-ed25519-1")
    env_b = sign_decision_payload(decision_payload=payload, private_key_b64=keys["private_key"], public_key_id="pk-ed25519-1")
    assert env_a["payload_hash"] == env_b["payload_hash"]
    assert env_a["signature"] == env_b["signature"]


def test_canonical_serialization_consistency() -> None:
    payload_a = _decision_payload()
    payload_b = dict(payload_a)
    assert canonical_json_bytes(payload_a, exclude_fields={"payload_hash", "signature"}) == canonical_json_bytes(
        payload_b, exclude_fields={"payload_hash", "signature"}
    )


def test_legacy_unsigned_marker_supported(tmp_path: Path) -> None:
    registry = PublicKeyRegistry(tmp_path / "registry.json")
    payload = _decision_payload()
    payload["signing_algorithm"] = "LEGACY_UNSIGNED_DEMO_ONLY"
    result = verify_signed_decision_payload(decision_payload=payload, registry=registry, allow_legacy_unsigned_demo_only=True)
    assert result.verification_mode == "legacy_unsigned_demo_only"


def test_agent_key_ownership_mismatch_fails(tmp_path: Path) -> None:
    registry, keys = _registry_with_key(tmp_path, public_key_id="pk-owner-a")
    payload = _decision_payload()
    payload["agent_id"] = "agent_sig_test_b"
    payload.update(sign_decision_payload(decision_payload=payload, private_key_b64=keys["private_key"], public_key_id="pk-owner-a"))
    with pytest.raises(AgentKeyOwnershipMismatchError):
        verify_decision_intake_trust_boundary(
            decision_payload=payload,
            registry=registry,
            allow_legacy_unsigned_demo_only=True,
            external_mode=True,
        )


def test_legacy_unsigned_rejected_in_external_mode(tmp_path: Path) -> None:
    registry = PublicKeyRegistry(tmp_path / "registry.json")
    payload = _decision_payload()
    payload["signing_algorithm"] = "LEGACY_UNSIGNED_DEMO_ONLY"
    with pytest.raises(LegacyUnsignedExternalNotAllowedError):
        verify_decision_intake_trust_boundary(
            decision_payload=payload,
            registry=registry,
            allow_legacy_unsigned_demo_only=True,
            external_mode=True,
        )


def test_timezone_equivalent_payload_verifies_with_z_and_plus00(tmp_path: Path) -> None:
    registry, keys = _registry_with_key(tmp_path)
    payload = _decision_payload()
    payload["created_at"] = "2026-05-14T12:00:00Z"
    payload.update(sign_decision_payload(decision_payload=payload, private_key_b64=keys["private_key"], public_key_id="pk-ed25519-1"))
    payload["created_at"] = "2026-05-14T12:00:00+00:00"
    result = verify_signed_decision_payload(decision_payload=payload, registry=registry, allow_legacy_unsigned_demo_only=False)
    assert result.verified is True


def test_timezone_offset_equivalent_payload_verifies(tmp_path: Path) -> None:
    registry, keys = _registry_with_key(tmp_path)
    payload = _decision_payload()
    payload["created_at"] = "2026-05-14T14:00:00+02:00"
    payload.update(sign_decision_payload(decision_payload=payload, private_key_b64=keys["private_key"], public_key_id="pk-ed25519-1"))
    payload["created_at"] = "2026-05-14T12:00:00Z"
    result = verify_signed_decision_payload(decision_payload=payload, registry=registry, allow_legacy_unsigned_demo_only=False)
    assert result.verified is True


def test_reordered_fields_do_not_break_verification(tmp_path: Path) -> None:
    registry, keys = _registry_with_key(tmp_path)
    payload = _decision_payload()
    payload.update(sign_decision_payload(decision_payload=payload, private_key_b64=keys["private_key"], public_key_id="pk-ed25519-1"))
    reordered = dict(reversed(list(payload.items())))
    result = verify_signed_decision_payload(decision_payload=reordered, registry=registry, allow_legacy_unsigned_demo_only=False)
    assert result.verified is True
