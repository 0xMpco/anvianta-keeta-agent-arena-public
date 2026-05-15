from __future__ import annotations

import json
from pathlib import Path

from agent_arena.kernel.manifest_chain import (
    append_manifest_chain_entry,
    latest_manifest_hash,
    load_manifest_chain,
    render_manifest_chain_validation_report,
    validate_manifest_chain,
    validate_manifest_chain_entries,
)


def _mk_manifest(path: Path, manifest_hash: str) -> None:
    payload = {"round_manifest_hash": manifest_hash}
    path.write_text(json.dumps(payload, ensure_ascii=True) + "\n", encoding="utf-8")


def test_empty_chain_loads_cleanly(tmp_path: Path) -> None:
    chain = tmp_path / "manifest_chain_v1.jsonl"
    assert load_manifest_chain(chain) == []
    assert latest_manifest_hash(chain) is None
    result = validate_manifest_chain(chain)
    assert result["status"] == "PASS"
    assert result["entry_count"] == 0


def test_first_and_second_entries_link_correctly(tmp_path: Path) -> None:
    chain = tmp_path / "manifest_chain_v1.jsonl"
    m1 = tmp_path / "m1.json"
    m2 = tmp_path / "m2.json"
    h1 = "sha256:" + ("1" * 64)
    h2 = "sha256:" + ("2" * 64)
    _mk_manifest(m1, h1)
    _mk_manifest(m2, h2)

    e1 = append_manifest_chain_entry(
        path=chain,
        round_id="round_1",
        round_manifest_path=m1,
        round_manifest_hash=h1,
        previous_round_manifest_hash=None,
        appended_at="2026-01-01T00:00:00Z",
    )
    assert e1["previous_round_manifest_hash"] is None

    e2 = append_manifest_chain_entry(
        path=chain,
        round_id="round_2",
        round_manifest_path=m2,
        round_manifest_hash=h2,
        previous_round_manifest_hash=h1,
        appended_at="2026-01-01T00:01:00Z",
    )
    assert e2["previous_round_manifest_hash"] == h1
    assert latest_manifest_hash(chain) == h2
    assert validate_manifest_chain(chain)["status"] == "PASS"


def test_broken_previous_hash_detected() -> None:
    entries = [
        {
            "schema_version": "agent_arena.manifest_chain_entry.v1",
            "chain_index": 0,
            "round_id": "r1",
            "round_manifest_path": "/tmp/a.json",
            "round_manifest_hash": "sha256:a",
            "previous_round_manifest_hash": None,
            "appended_at": "2026-01-01T00:00:00Z",
        },
        {
            "schema_version": "agent_arena.manifest_chain_entry.v1",
            "chain_index": 1,
            "round_id": "r2",
            "round_manifest_path": "/tmp/b.json",
            "round_manifest_hash": "sha256:b",
            "previous_round_manifest_hash": "sha256:wrong",
            "appended_at": "2026-01-01T00:01:00Z",
        },
    ]
    out = validate_manifest_chain_entries(entries)
    assert out["status"] == "FAIL"
    assert any("broken previous hash link" in e for e in out["errors"])


def test_duplicate_hash_detected(tmp_path: Path) -> None:
    chain = tmp_path / "manifest_chain_v1.jsonl"
    m1 = tmp_path / "m1.json"
    m2 = tmp_path / "m2.json"
    h1 = "sha256:" + ("a" * 64)
    _mk_manifest(m1, h1)
    _mk_manifest(m2, h1)

    append_manifest_chain_entry(
        path=chain,
        round_id="round_1",
        round_manifest_path=m1,
        round_manifest_hash=h1,
        previous_round_manifest_hash=None,
        appended_at="2026-01-01T00:00:00Z",
    )
    append_manifest_chain_entry(
        path=chain,
        round_id="round_2",
        round_manifest_path=m2,
        round_manifest_hash=h1,
        previous_round_manifest_hash=h1,
        appended_at="2026-01-01T00:01:00Z",
    )

    out = validate_manifest_chain(chain)
    assert out["status"] == "FAIL"
    assert any("duplicate round_manifest_hash" in e for e in out["errors"])


def test_chain_index_gap_detected() -> None:
    entries = [
        {
            "schema_version": "agent_arena.manifest_chain_entry.v1",
            "chain_index": 0,
            "round_id": "r1",
            "round_manifest_path": "/tmp/a.json",
            "round_manifest_hash": "sha256:a",
            "previous_round_manifest_hash": None,
            "appended_at": "2026-01-01T00:00:00Z",
        },
        {
            "schema_version": "agent_arena.manifest_chain_entry.v1",
            "chain_index": 2,
            "round_id": "r2",
            "round_manifest_path": "/tmp/b.json",
            "round_manifest_hash": "sha256:b",
            "previous_round_manifest_hash": "sha256:a",
            "appended_at": "2026-01-01T00:01:00Z",
        },
    ]
    out = validate_manifest_chain_entries(entries)
    assert out["status"] == "FAIL"
    assert any("chain_index gap" in e for e in out["errors"])


def test_validation_report_status_is_clear() -> None:
    report = render_manifest_chain_validation_report(
        {
            "status": "PASS",
            "chain_path": "/tmp/x.jsonl",
            "entry_count": 2,
            "latest_round_manifest_hash": "sha256:abc",
            "errors": [],
        }
    )
    assert "Status: `PASS`" in report
