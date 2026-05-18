from __future__ import annotations

import json
import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "agent_arena" / "identity" / "key_registry_root.py"
SPEC = importlib.util.spec_from_file_location("key_registry_root", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
build_key_registry_root_publication = MODULE.build_key_registry_root_publication
verify_key_registry_root_publication = MODULE.verify_key_registry_root_publication


def _seed_registry(tmp_path: Path) -> tuple[Path, Path]:
    registry = tmp_path / "public_key_registry_v1.json"
    audit = tmp_path / "public_key_audit_log_v1.jsonl"
    registry.write_text(
        json.dumps(
            {
                "schema_version": "agent_arena.public_key_registry.v1",
                "updated_at": "2026-05-14T00:00:00Z",
                "keys": [{"agent_id": "a", "public_key_id": "k1", "public_key": "abcabcabcabcabcabc", "created_at": "2026-05-14T00:00:00Z", "status": "active"}],
            },
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    audit.write_text(
        json.dumps(
            {
                "schema_version": "agent_arena.key_audit_event.v1",
                "event_id": "e1",
                "event_type": "key_registered",
                "agent_id": "a",
                "public_key_id": "k1",
                "occurred_at": "2026-05-14T00:00:00Z",
                "previous_status": None,
                "new_status": "active",
                "previous_event_hash": None,
                "event_hash": "sha256:" + "1" * 64,
            },
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return registry, audit


def test_key_registry_publication_passes_when_unchanged(tmp_path: Path) -> None:
    registry, audit = _seed_registry(tmp_path)
    publication = tmp_path / "publication.json"
    publication.write_text(json.dumps(build_key_registry_root_publication(registry_path=registry, audit_log_path=audit)), encoding="utf-8")
    out = verify_key_registry_root_publication(registry_path=registry, audit_log_path=audit, publication_path=publication)
    assert out["status"] == "PASS"


def test_key_registry_publication_fails_when_registry_changes(tmp_path: Path) -> None:
    registry, audit = _seed_registry(tmp_path)
    publication = tmp_path / "publication.json"
    publication.write_text(json.dumps(build_key_registry_root_publication(registry_path=registry, audit_log_path=audit)), encoding="utf-8")
    registry.write_text(json.dumps({"schema_version": "agent_arena.public_key_registry.v1", "updated_at": "2026-05-14T00:00:00Z", "keys": []}, sort_keys=True), encoding="utf-8")
    out = verify_key_registry_root_publication(registry_path=registry, audit_log_path=audit, publication_path=publication)
    assert out["status"] == "FAIL"


def test_key_registry_publication_fails_when_audit_changes(tmp_path: Path) -> None:
    registry, audit = _seed_registry(tmp_path)
    publication = tmp_path / "publication.json"
    publication.write_text(json.dumps(build_key_registry_root_publication(registry_path=registry, audit_log_path=audit)), encoding="utf-8")
    audit.write_text("{}\n", encoding="utf-8")
    out = verify_key_registry_root_publication(registry_path=registry, audit_log_path=audit, publication_path=publication)
    assert out["status"] == "FAIL"


def test_key_registry_publication_fails_when_files_missing(tmp_path: Path) -> None:
    publication = tmp_path / "publication.json"
    publication.write_text(json.dumps({"registry_sha256": None, "audit_log_sha256": None, "registry_root_hash": "sha256:" + "0" * 64}), encoding="utf-8")
    out = verify_key_registry_root_publication(
        registry_path=tmp_path / "missing_registry.json",
        audit_log_path=tmp_path / "missing_audit.jsonl",
        publication_path=publication,
    )
    assert out["status"] == "FAIL"
