from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from agent_arena.identity.ed25519_keys import generate_ed25519_keypair
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.identity.signing import sign_decision_payload
from agent_arena.kernel.decision_intake import DecisionIntake, DecisionIntakeError
from agent_arena.storage.jsonl_store import read_jsonl


FIXTURE_CONTEXTS = Path(__file__).resolve().parent / "fixtures" / "market_context_fixture_v1.jsonl"


def _base_payload(context_id: str) -> dict[str, object]:
    return {
        "schema_version": "agent_arena.agent_decision.v1",
        "agent_id": "intake_test_agent",
        "context_id": context_id,
        "action": "LONG",
        "confidence": 0.61,
        "target_exposure": 0.2,
        "reasoning": "Directional setup with conservative sizing.",
        "feature_refs_used": ["canonical_trend_label", "atr_pct_14"],
        "created_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "sdk_version": "test",
        "signing_algorithm": "LEGACY_UNSIGNED_DEMO_ONLY",
    }


def _signed_payload(payload: dict[str, object], *, private_key: str, public_key_id: str) -> dict[str, object]:
    envelope = sign_decision_payload(
        decision_payload=payload,
        private_key_b64=private_key,
        public_key_id=public_key_id,
    )
    return dict(payload) | envelope


def _context_ids() -> list[str]:
    rows = [json.loads(line) for line in FIXTURE_CONTEXTS.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [str(row["context_id"]) for row in rows]


def test_valid_decision_accepted(tmp_path: Path) -> None:
    output = tmp_path / "decisions_v1.jsonl"
    registry_path = tmp_path / "registry.json"
    keys = generate_ed25519_keypair()
    PublicKeyRegistry(registry_path).register(
        agent_id="intake_test_agent",
        public_key_id="pk-test-1",
        public_key=keys["public_key"],
    )
    intake = DecisionIntake(
        context_fixture_path=FIXTURE_CONTEXTS,
        decisions_output_path=output,
        public_key_registry_path=registry_path,
    )
    payload = _signed_payload(_base_payload(_context_ids()[0]), private_key=keys["private_key"], public_key_id="pk-test-1")
    record = intake.submit(payload)
    assert record["decision"]["payload_hash"].startswith("sha256:")
    assert record["verification_mode"] == "ed25519"
    rows = read_jsonl(output)
    assert len(rows) == 1


def test_unknown_context_id_rejected(tmp_path: Path) -> None:
    intake = DecisionIntake(
        context_fixture_path=FIXTURE_CONTEXTS,
        decisions_output_path=tmp_path / "decisions_v1.jsonl",
        allow_legacy_unsigned_demo_only=True,
    )
    with pytest.raises(DecisionIntakeError):
        intake.submit(_base_payload("ctx_missing_context_id"))


def test_forbidden_live_broker_wallet_fields_rejected(tmp_path: Path) -> None:
    intake = DecisionIntake(context_fixture_path=FIXTURE_CONTEXTS, decisions_output_path=tmp_path / "decisions_v1.jsonl")
    payload = _base_payload(_context_ids()[0])
    payload["broker_order_id"] = "123"
    with pytest.raises(DecisionIntakeError):
        intake.submit(payload)


def test_append_only_jsonl_writes_valid_records(tmp_path: Path) -> None:
    output = tmp_path / "decisions_v1.jsonl"
    intake = DecisionIntake(context_fixture_path=FIXTURE_CONTEXTS, decisions_output_path=output, allow_legacy_unsigned_demo_only=True)
    ids = _context_ids()
    payload_a = _base_payload(ids[0])
    payload_b = _base_payload(ids[1])
    payload_b["action"] = "NO_TRADE"
    payload_b["target_exposure"] = 0.0
    payload_b["reasoning"] = "No clear edge."
    intake.submit(payload_a)
    intake.submit(payload_b)
    rows = read_jsonl(output)
    assert len(rows) == 2
    assert rows[0]["record_version"] == "agent_arena.decision_record.v1"
    assert rows[1]["record_version"] == "agent_arena.decision_record.v1"


def test_unknown_key_rejected_for_signed_decision(tmp_path: Path) -> None:
    output = tmp_path / "decisions_v1.jsonl"
    keys = generate_ed25519_keypair()
    intake = DecisionIntake(
        context_fixture_path=FIXTURE_CONTEXTS,
        decisions_output_path=output,
        public_key_registry_path=tmp_path / "registry.json",
    )
    payload = _signed_payload(_base_payload(_context_ids()[0]), private_key=keys["private_key"], public_key_id="unknown-key")
    with pytest.raises(DecisionIntakeError, match="Unknown public_key_id"):
        intake.submit(payload)


def test_unsigned_external_decision_rejected(tmp_path: Path) -> None:
    intake = DecisionIntake(
        context_fixture_path=FIXTURE_CONTEXTS,
        decisions_output_path=tmp_path / "decisions_v1.jsonl",
        allow_legacy_unsigned_demo_only=False,
    )
    payload = _base_payload(_context_ids()[0])
    payload.pop("signing_algorithm", None)
    with pytest.raises(DecisionIntakeError, match="Unsupported signing algorithm"):
        intake.submit(payload, external_mode=True)


def test_legacy_unsigned_external_rejected(tmp_path: Path) -> None:
    intake = DecisionIntake(
        context_fixture_path=FIXTURE_CONTEXTS,
        decisions_output_path=tmp_path / "decisions_v1.jsonl",
        allow_legacy_unsigned_demo_only=True,
    )
    payload = _base_payload(_context_ids()[0])
    with pytest.raises(DecisionIntakeError, match="not allowed in external mode"):
        intake.submit(payload, external_mode=True)
