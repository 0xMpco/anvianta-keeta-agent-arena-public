from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from agent_arena.contracts.artifact_provenance import (
    ArtifactProvenanceEdgeV1,
    ArtifactProvenanceGraphV1,
    ArtifactReferenceV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash, sha256_file

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROVENANCE_GRAPH_PATH = ROOT / "runtime" / "provenance" / "artifact_provenance_latest.json"


def _read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _read_json_or_jsonl(path: Path) -> tuple[dict[str, Any], list[str]]:
    warnings: list[str] = []
    if not path.exists():
        return {}, warnings

    text = path.read_text(encoding="utf-8")
    if not text.strip():
        warnings.append(f"empty artifact file: {path}")
        return {}, warnings

    # First attempt strict JSON document parse.
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        payload = None
    if isinstance(payload, dict):
        return payload, warnings
    if payload is not None:
        warnings.append(f"artifact payload is JSON but not object; treating as metadata-missing: {path}")
        return {}, warnings

    # Fallback to JSONL parsing for append-only logs.
    records: list[dict[str, Any]] = []
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        try:
            row = json.loads(stripped)
        except json.JSONDecodeError as exc:
            warnings.append(f"malformed JSONL line {line_no} in {path}: {exc.msg}")
            continue
        if isinstance(row, dict):
            records.append(row)
        else:
            warnings.append(f"non-object JSONL line {line_no} in {path}; ignored")

    if not records:
        warnings.append(f"no valid JSON object records found in JSONL artifact: {path}")
        return {}, warnings

    # Deterministic metadata extraction from append-only logs.
    latest = records[-1]
    if "created_at" not in latest and isinstance(latest.get("occurred_at"), str):
        latest = {**latest, "created_at": latest["occurred_at"]}
    return latest, warnings


def _ref(
    *,
    artifact_type: str,
    artifact_id: str,
    path: Path,
    limitations: list[str] | None = None,
    anchor_status: str = "LOCAL_ONLY",
) -> tuple[ArtifactReferenceV1, list[str]]:
    payload, parse_warnings = _read_json_or_jsonl(path)
    created_at = payload.get("generated_at") or payload.get("created_at")
    schema_version = payload.get("schema_version") if isinstance(payload.get("schema_version"), str) else None
    created = None
    if isinstance(created_at, str):
        try:
            created = datetime.fromisoformat(created_at.replace("Z", "+00:00")).astimezone(UTC)
        except ValueError:
            created = None
    return (
        ArtifactReferenceV1(
            artifact_type=artifact_type,
            artifact_id=artifact_id,
            path=str(path),
            artifact_hash=sha256_file(path),
            created_at=created,
            artifact_schema_version=schema_version,
            anchor_status=anchor_status,
            limitations=limitations or [],
        ),
        parse_warnings,
    )


def _compute_graph_hash(graph: ArtifactProvenanceGraphV1) -> str:
    payload = graph.model_dump(mode="json")
    payload.pop("graph_id", None)
    payload.pop("generated_at", None)
    payload.pop("graph_hash", None)
    return canonical_json_hash(payload)


def build_artifact_provenance_graph(
    *,
    root_artifact_id: str = "public_verifier_bundle",
    generated_at: datetime | None = None,
    public_verifier_bundle_manifest_path: Path = ROOT / "artifacts" / "public_verifier_bundle" / "bundle_manifest.json",
    leaderboard_split_path: Path = ROOT / "runtime" / "dashboard" / "leaderboard_split_latest.json",
    commit_reveal_audit_dir: Path = ROOT / "runtime" / "commit_reveal" / "audit",
    key_audit_log_path: Path = ROOT / "runtime" / "identity" / "public_key_audit_log_v1.jsonl",
    admission_registry_path: Path = ROOT / "runtime" / "admission" / "admission_registry_v1.json",
    decision_ledger_manifest_path: Path = ROOT / "artifacts" / "decision_intake_ledger" / "decision_intake_ledger_manifest.json",
    reward_policy_summary_path: Path = ROOT / "runtime" / "token" / "token_utility_spec_v1.json",
) -> ArtifactProvenanceGraphV1:
    references: list[ArtifactReferenceV1] = []
    edges: list[ArtifactProvenanceEdgeV1] = []
    warnings: list[str] = []

    def add_optional_ref(*, artifact_type: str, artifact_id: str, path: Path, relationship: str, from_id: str) -> None:
        if not path.exists():
            warnings.append(f"missing optional artifact: {artifact_type} at {path}")
            return
        ref, parse_warnings = _ref(artifact_type=artifact_type, artifact_id=artifact_id, path=path)
        references.append(ref)
        warnings.extend(parse_warnings)
        edges.append(ArtifactProvenanceEdgeV1(from_artifact_id=from_id, to_artifact_id=artifact_id, relationship=relationship))

    add_optional_ref(
        artifact_type="public_verifier_bundle_manifest",
        artifact_id="public_verifier_bundle",
        path=public_verifier_bundle_manifest_path,
        relationship="root_includes_public_verifier_bundle_manifest",
        from_id=root_artifact_id,
    )
    add_optional_ref(
        artifact_type="leaderboard_split_artifact",
        artifact_id="leaderboard_split",
        path=leaderboard_split_path,
        relationship="split_derived_from_public_leaderboard",
        from_id="public_verifier_bundle",
    )
    add_optional_ref(
        artifact_type="admission_registry",
        artifact_id="admission_registry",
        path=admission_registry_path,
        relationship="leaderboard_uses_admission_registry",
        from_id="leaderboard_split",
    )
    add_optional_ref(
        artifact_type="decision_ledger_manifest",
        artifact_id="decision_ledger_manifest",
        path=decision_ledger_manifest_path,
        relationship="leaderboard_derived_from_decision_ledger",
        from_id="leaderboard_split",
    )
    add_optional_ref(
        artifact_type="key_audit_log",
        artifact_id="key_audit_log",
        path=key_audit_log_path,
        relationship="bundle_includes_public_key_snapshot",
        from_id="public_verifier_bundle",
    )
    add_optional_ref(
        artifact_type="points_only_policy_summary",
        artifact_id="points_only_policy",
        path=reward_policy_summary_path,
        relationship="leaderboard_references_points_only_policy",
        from_id="leaderboard_split",
    )

    if commit_reveal_audit_dir.exists():
        audit_files = sorted(commit_reveal_audit_dir.glob("*.json"))
        if audit_files:
            first = audit_files[0]
            ref, parse_warnings = _ref(
                artifact_type="commit_reveal_audit_sample",
                artifact_id="commit_reveal_audit_sample",
                path=first,
                limitations=[f"Sample reference from {len(audit_files)} available commit/reveal audit artifacts."],
                anchor_status="NOT_ANCHORED",
            )
            references.append(ref)
            warnings.extend(parse_warnings)
            edges.append(
                ArtifactProvenanceEdgeV1(
                    from_artifact_id="public_verifier_bundle",
                    to_artifact_id="commit_reveal_audit_sample",
                    relationship="bundle_includes_commit_reveal_audit",
                )
            )
        else:
            warnings.append(f"commit_reveal_audit_dir has no *.json artifacts: {commit_reveal_audit_dir}")
    else:
        warnings.append(f"missing optional artifact directory: commit_reveal_audit_dir at {commit_reveal_audit_dir}")

    references.sort(key=lambda row: (row.artifact_type, row.artifact_id, row.artifact_hash))
    edges.sort(key=lambda row: (row.from_artifact_id, row.to_artifact_id, row.relationship))

    graph = ArtifactProvenanceGraphV1(
        graph_id=f"provgraph_{uuid4().hex[:16]}",
        generated_at=(generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0),
        graph_hash="sha256:" + "0" * 64,
        root_artifact_id=root_artifact_id,
        references=references,
        edges=edges,
        warnings=warnings,
        limitations=[
            "Graph links local artifacts and hashes; it does not provide immutable anchoring.",
            "Missing optional artifacts emit warnings and reduce coverage.",
        ],
    )
    return graph.model_copy(update={"graph_hash": _compute_graph_hash(graph)})


def write_artifact_provenance_graph(*, graph: ArtifactProvenanceGraphV1, output_path: Path = DEFAULT_PROVENANCE_GRAPH_PATH) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(graph.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return output_path
