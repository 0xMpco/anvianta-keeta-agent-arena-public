from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from agent_arena.identity.ed25519_keys import generate_ed25519_keypair
from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.identity.signing import sign_decision_payload
from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1
from agent_arena.kernel.commit_reveal import CommitRevealStorageV1, build_commitment, build_reveal, verify_reveal_against_commitment
from agent_arena.registration.admission_registry import AdmissionRegistryV1
from agent_arena.storage.exceptions import StoragePathTraversalError
from agent_arena.storage.factory import create_storage_backend
from agent_arena.storage.sqlite_storage import SQLiteStorage


def test_sqlite_write_read_json(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "store.sqlite")
    storage.write_json("state.json", {"status": "ok"})
    assert storage.read_json("state.json") == {"status": "ok"}


def test_sqlite_append_read_jsonl(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "store.sqlite")
    storage.append_jsonl("rows.jsonl", {"a": 1})
    storage.append_jsonl("rows.jsonl", {"a": 2})
    assert storage.read_jsonl("rows.jsonl") == [{"a": 1}, {"a": 2}]


def test_sqlite_traversal_rejected(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "store.sqlite")
    with pytest.raises(StoragePathTraversalError):
        storage.write_json("../escape.json", {"x": 1})


def test_storage_factory_backend_selection(tmp_path: Path, monkeypatch) -> None:
    local = create_storage_backend(base_dir=tmp_path, backend="local_file")
    assert local.__class__.__name__ == "LocalFileStorage"
    monkeypatch.setenv("ANVIANTA_STORAGE_BACKEND", "sqlite")
    sqlite = create_storage_backend(base_dir=tmp_path)
    assert sqlite.__class__.__name__ == "SQLiteStorage"


def test_sqlite_transaction_rollback_if_error(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "store.sqlite")
    try:
        with storage._tx() as conn:  # noqa: SLF001 - transactional behavior check
            conn.execute("INSERT INTO json_documents(key, payload_json, updated_at) VALUES(?, ?, ?)", ("a.json", "{}", "2026-05-14T00:00:00+00:00"))
            raise RuntimeError("force rollback")
    except RuntimeError:
        pass
    assert storage.read_json("a.json") == {}


def _signed_payload(*, private_key: str, public_key_id: str) -> dict[str, object]:
    payload: dict[str, object] = {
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
    payload.update(sign_decision_payload(decision_payload=payload, private_key_b64=private_key, public_key_id=public_key_id))
    return payload


def test_commit_reveal_storage_works_with_sqlite(tmp_path: Path) -> None:
    keys = generate_ed25519_keypair()
    registry = PublicKeyRegistry(tmp_path / "registry.json")
    registry.register(agent_id="agent_sig_test", public_key_id="pk-ed25519-1", public_key=keys["public_key"])
    payload = _signed_payload(private_key=keys["private_key"], public_key_id="pk-ed25519-1")
    storage = CommitRevealStorageV1(tmp_path / "runtime" / "commit_reveal", storage=SQLiteStorage(tmp_path / "commit_reveal.sqlite"))
    now = datetime.now(UTC).replace(microsecond=0)
    commitment = build_commitment(
        storage=storage,
        agent_id="agent_sig_test",
        public_key_id="pk-ed25519-1",
        round_id="round_001",
        context_window_id="ctxw_001",
        decision_payload=payload,
        nonce="nonce-12345",
        commit_deadline=now + timedelta(minutes=1),
        reveal_deadline=now + timedelta(minutes=2),
        now=now,
    )
    reveal = build_reveal(
        commitment_id=commitment.commitment_id,
        agent_id="agent_sig_test",
        round_id="round_001",
        context_window_id="ctxw_001",
        decision_payload=payload,
        nonce="nonce-12345",
    )
    result = verify_reveal_against_commitment(
        storage=storage,
        reveal=reveal,
        registry=registry,
        allow_legacy_unsigned_demo_only=False,
        external_mode=True,
    )
    assert result.status.value == "PASS"


def test_admission_registry_works_with_sqlite(tmp_path: Path) -> None:
    storage = SQLiteStorage(tmp_path / "admission.sqlite")
    registry = AdmissionRegistryV1(
        registry_path=tmp_path / "admission_registry_v1.json",
        audit_log_path=tmp_path / "admission_audit_v1.jsonl",
        storage=storage,
    )
    created = registry.upsert_admission_profile(
        profile=AgentAdmissionProfileV1(
            agent_id="agent_sqlite_1",
            tier="TIER_1_REGISTERED_SIGNED",
            status="APPROVED",
            signed_identity_required=True,
            reward_eligible=False,
        )
    )
    assert created.agent_id == "agent_sqlite_1"
