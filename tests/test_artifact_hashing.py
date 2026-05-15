from __future__ import annotations

from pathlib import Path

from agent_arena.kernel.artifact_hashing import build_manifest_hash, canonical_json_hash, sha256_file


def test_file_hash_stable(tmp_path: Path) -> None:
    p = tmp_path / "a.txt"
    p.write_text("hello\n", encoding="utf-8")
    h1 = sha256_file(p)
    h2 = sha256_file(p)
    assert h1 == h2


def test_canonical_json_hash_stable_key_order() -> None:
    a = {"b": 2, "a": 1, "c": {"y": 2, "x": 1}}
    b = {"c": {"x": 1, "y": 2}, "a": 1, "b": 2}
    assert canonical_json_hash(a) == canonical_json_hash(b)


def test_manifest_hash_excludes_generated_at_and_hash() -> None:
    base = {
        "round_id": "round_x",
        "generated_at": "2026-01-01T00:00:00Z",
        "round_manifest_hash": "placeholder",
        "x": 1,
    }
    changed = dict(base)
    changed["generated_at"] = "2027-01-01T00:00:00Z"
    changed["round_manifest_hash"] = "different"
    assert build_manifest_hash(base) == build_manifest_hash(changed)

