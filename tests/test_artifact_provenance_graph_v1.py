from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.proof.artifact_provenance import build_artifact_provenance_graph


def _write_json(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=True, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def test_graph_hash_deterministic(tmp_path: Path) -> None:
    base = tmp_path
    _write_json(base / "bundle_manifest.json", {"schema_version": "x", "generated_at": "2026-05-14T12:00:00Z"})
    _write_json(base / "leaderboard_split.json", {"schema_version": "y"})
    _write_json(base / "admission_registry.json", {"schema_version": "z"})
    _write_json(base / "decision_manifest.json", {"schema_version": "k"})
    _write_json(base / "token_policy.json", {"schema_version": "t"})
    _write_json(base / "key_audit_log_v1.jsonl", {"schema_version": "ka"})
    audit_dir = base / "audit"
    _write_json(audit_dir / "sample.json", {"schema_version": "audit"})

    ts = datetime(2026, 5, 14, 12, 0, 0, tzinfo=UTC)
    a = build_artifact_provenance_graph(
        generated_at=ts,
        public_verifier_bundle_manifest_path=base / "bundle_manifest.json",
        leaderboard_split_path=base / "leaderboard_split.json",
        admission_registry_path=base / "admission_registry.json",
        decision_ledger_manifest_path=base / "decision_manifest.json",
        reward_policy_summary_path=base / "token_policy.json",
        key_audit_log_path=base / "key_audit_log_v1.jsonl",
        commit_reveal_audit_dir=audit_dir,
    )
    b = build_artifact_provenance_graph(
        generated_at=ts,
        public_verifier_bundle_manifest_path=base / "bundle_manifest.json",
        leaderboard_split_path=base / "leaderboard_split.json",
        admission_registry_path=base / "admission_registry.json",
        decision_ledger_manifest_path=base / "decision_manifest.json",
        reward_policy_summary_path=base / "token_policy.json",
        key_audit_log_path=base / "key_audit_log_v1.jsonl",
        commit_reveal_audit_dir=audit_dir,
    )
    assert a.graph_hash == b.graph_hash


def test_graph_warnings_for_missing_optional_artifacts(tmp_path: Path) -> None:
    graph = build_artifact_provenance_graph(
        public_verifier_bundle_manifest_path=tmp_path / "missing_bundle.json",
        leaderboard_split_path=tmp_path / "missing_split.json",
        admission_registry_path=tmp_path / "missing_adm.json",
        decision_ledger_manifest_path=tmp_path / "missing_dec.json",
        reward_policy_summary_path=tmp_path / "missing_policy.json",
        key_audit_log_path=tmp_path / "missing_key.json",
        commit_reveal_audit_dir=tmp_path / "missing_audit",
    )
    assert len(graph.warnings) >= 3


def test_graph_includes_expected_edge_relationships(tmp_path: Path) -> None:
    _write_json(tmp_path / "bundle_manifest.json", {"schema_version": "x"})
    _write_json(tmp_path / "leaderboard_split.json", {"schema_version": "y"})
    _write_json(tmp_path / "admission_registry.json", {"schema_version": "z"})
    _write_json(tmp_path / "decision_manifest.json", {"schema_version": "k"})
    _write_json(tmp_path / "token_policy.json", {"schema_version": "t"})
    _write_json(tmp_path / "key_audit.json", {"schema_version": "ka"})
    _write_json(tmp_path / "audit" / "a.json", {"schema_version": "audit"})

    graph = build_artifact_provenance_graph(
        public_verifier_bundle_manifest_path=tmp_path / "bundle_manifest.json",
        leaderboard_split_path=tmp_path / "leaderboard_split.json",
        admission_registry_path=tmp_path / "admission_registry.json",
        decision_ledger_manifest_path=tmp_path / "decision_manifest.json",
        reward_policy_summary_path=tmp_path / "token_policy.json",
        key_audit_log_path=tmp_path / "key_audit.json",
        commit_reveal_audit_dir=tmp_path / "audit",
    )
    relationships = {edge.relationship for edge in graph.edges}
    assert "leaderboard_uses_admission_registry" in relationships
    assert "bundle_includes_commit_reveal_audit" in relationships


def test_anchor_status_never_claims_immutable(tmp_path: Path) -> None:
    _write_json(tmp_path / "bundle_manifest.json", {"schema_version": "x"})
    graph = build_artifact_provenance_graph(public_verifier_bundle_manifest_path=tmp_path / "bundle_manifest.json")
    statuses = {ref.anchor_status for ref in graph.references}
    assert "IMMUTABLE" not in statuses


def test_tampered_reference_changes_graph_hash(tmp_path: Path) -> None:
    p = tmp_path / "bundle_manifest.json"
    _write_json(p, {"schema_version": "x", "value": 1})
    g1 = build_artifact_provenance_graph(public_verifier_bundle_manifest_path=p)
    _write_json(p, {"schema_version": "x", "value": 2})
    g2 = build_artifact_provenance_graph(public_verifier_bundle_manifest_path=p)
    assert g1.graph_hash != g2.graph_hash


def test_key_audit_jsonl_is_parsed_without_crash(tmp_path: Path) -> None:
    _write_json(tmp_path / "bundle_manifest.json", {"schema_version": "x"})
    key_log = tmp_path / "key_audit_log_v1.jsonl"
    key_log.write_text(
        "\n".join(
            [
                json.dumps({"schema_version": "agent_arena.key_audit_event.v1", "occurred_at": "2026-05-14T12:00:00Z"}),
                json.dumps({"schema_version": "agent_arena.key_audit_event.v1", "occurred_at": "2026-05-14T12:00:01Z"}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    graph = build_artifact_provenance_graph(
        public_verifier_bundle_manifest_path=tmp_path / "bundle_manifest.json",
        key_audit_log_path=key_log,
    )
    key_refs = [ref for ref in graph.references if ref.artifact_id == "key_audit_log"]
    assert len(key_refs) == 1
    assert key_refs[0].artifact_schema_version == "agent_arena.key_audit_event.v1"
    assert key_refs[0].created_at is not None


def test_jsonl_malformed_lines_warn_but_do_not_crash(tmp_path: Path) -> None:
    _write_json(tmp_path / "bundle_manifest.json", {"schema_version": "x"})
    key_log = tmp_path / "key_audit_log_v1.jsonl"
    key_log.write_text(
        "\n".join(
            [
                '{"schema_version":"agent_arena.key_audit_event.v1","occurred_at":"2026-05-14T12:00:00Z"}',
                '{"schema_version":"agent_arena.key_audit_event.v1","occurred_at":"2026-05-14T12:00:01Z"',
                '{"schema_version":"agent_arena.key_audit_event.v1","occurred_at":"2026-05-14T12:00:02Z"}',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    graph = build_artifact_provenance_graph(
        public_verifier_bundle_manifest_path=tmp_path / "bundle_manifest.json",
        key_audit_log_path=key_log,
    )
    assert any("malformed JSONL line" in warning for warning in graph.warnings)
    key_refs = [ref for ref in graph.references if ref.artifact_id == "key_audit_log"]
    assert len(key_refs) == 1


def test_empty_jsonl_warns_deterministically(tmp_path: Path) -> None:
    _write_json(tmp_path / "bundle_manifest.json", {"schema_version": "x"})
    key_log = tmp_path / "key_audit_log_v1.jsonl"
    key_log.write_text("", encoding="utf-8")
    graph = build_artifact_provenance_graph(
        public_verifier_bundle_manifest_path=tmp_path / "bundle_manifest.json",
        key_audit_log_path=key_log,
    )
    assert any("empty artifact file" in warning for warning in graph.warnings)
    key_refs = [ref for ref in graph.references if ref.artifact_id == "key_audit_log"]
    assert len(key_refs) == 1
