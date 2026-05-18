from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.proof.keeta_receipt_evidence import summarize_keeta_receipt

ROOT = Path(__file__).resolve().parents[2]

KEETA_RECEIPT_RELATIVE_PATH = "runtime/keeta/anchor_receipts/anchor_receipt_latest.json"

SAFE_CLAIMS = [
    "Root hash mirror artifacts improve tamper-evidence for published release evidence.",
    "Aggregate root hash is deterministic for a fixed source artifact set and content.",
    "This mirror is suitable for append-only publication on public read surfaces.",
]

FORBIDDEN_CLAIMS = [
    "immutable proof",
    "trustless proof",
    "on-chain proof",
    "blockchain anchor",
    "external verifier network",
]

LIMITATIONS = [
    "Root hash mirror does not provide immutable anchoring.",
    "Root hash mirror does not prove artifact completeness beyond configured paths.",
    "Root hash mirror does not remove operator trust requirements.",
]


def _sha256_bytes(data: bytes) -> str:
    return f"sha256:{hashlib.sha256(data).hexdigest()}"


def _canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _line_count(path: Path) -> int:
    return sum(1 for _ in path.open("r", encoding="utf-8"))


def _resolve_artifact(path_text: str) -> Path:
    candidate = Path(path_text)
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    resolved = candidate.resolve()
    try:
        resolved.relative_to(ROOT)
    except ValueError as exc:
        raise ValueError(f"artifact path escapes project root: {path_text}") from exc
    return resolved


def _artifact_entry(spec: dict[str, str]) -> dict[str, Any]:
    artifact_path = _resolve_artifact(spec["artifact_path"])
    exists = artifact_path.exists() and artifact_path.is_file()
    entry: dict[str, Any] = {
        "artifact_name": spec["artifact_name"],
        "artifact_path": str(artifact_path.relative_to(ROOT)),
        "artifact_type": spec["artifact_type"],
        "exists": exists,
        "size_bytes": 0,
        "sha256": None,
    }
    if not exists:
        return entry

    raw = artifact_path.read_bytes()
    entry["size_bytes"] = len(raw)
    entry["sha256"] = _sha256_bytes(raw)

    artifact_type = spec["artifact_type"]
    if artifact_type == "jsonl":
        entry["line_count"] = _line_count(artifact_path)
        parsed = [json.loads(line) for line in artifact_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        entry["canonical_hash"] = _sha256_bytes(_canonical_json_bytes(parsed))
    elif artifact_type == "json":
        parsed = json.loads(artifact_path.read_text(encoding="utf-8"))
        entry["canonical_hash"] = _sha256_bytes(_canonical_json_bytes(parsed))

    return entry


def default_artifact_specs() -> list[dict[str, str]]:
    return [
        {"artifact_name": "public_verifier_bundle_manifest", "artifact_path": "artifacts/public_verifier_bundle/bundle_manifest.json", "artifact_type": "json"},
        {"artifact_name": "commitments_jsonl", "artifact_path": "runtime/commit_reveal/commitments_v1.jsonl", "artifact_type": "jsonl"},
        {"artifact_name": "reveals_jsonl", "artifact_path": "runtime/commit_reveal/reveals_v1.jsonl", "artifact_type": "jsonl"},
        {"artifact_name": "commit_reveal_audits_jsonl", "artifact_path": "artifacts/public_verifier_bundle/commit_reveal_audits.jsonl", "artifact_type": "jsonl"},
        {"artifact_name": "holdout_manifest", "artifact_path": "runtime/holdout/holdout_manifest_v1.json", "artifact_type": "json"},
        {"artifact_name": "leaderboard_split", "artifact_path": "runtime/dashboard/leaderboard_split_latest.json", "artifact_type": "json"},
        {"artifact_name": "provenance_graph", "artifact_path": "runtime/provenance/artifact_provenance_latest.json", "artifact_type": "json"},
        {"artifact_name": "public_key_registry", "artifact_path": "runtime/identity/public_key_registry_v1.json", "artifact_type": "json"},
        {"artifact_name": "institutional_checkpoint", "artifact_path": "runtime/checkpoints/institutional_trust_checkpoint_2026_05_14.json", "artifact_type": "json"},
        {"artifact_name": "trust_gate_release_summary", "artifact_path": "runtime/trust/release_profile_trust_gate_summary_latest.json", "artifact_type": "json"},
        {"artifact_name": "keeta_anchor_receipt_latest", "artifact_path": "runtime/keeta/anchor_receipts/anchor_receipt_latest.json", "artifact_type": "json"},
    ]


def build_public_root_hash_mirror(*, project: str, environment_label: str, artifact_specs: list[dict[str, str]] | None = None, generated_at: str | None = None) -> dict[str, Any]:
    specs = artifact_specs or default_artifact_specs()
    entries = sorted((_artifact_entry(spec) for spec in specs), key=lambda row: (row["artifact_path"], row["artifact_name"]))
    missing = [row["artifact_name"] for row in entries if not row["exists"]]
    warnings = []
    if missing:
        warnings.append(f"missing artifacts: {', '.join(sorted(missing))}")

    aggregate_material = [
        {
            "artifact_name": row["artifact_name"],
            "artifact_path": row["artifact_path"],
            "artifact_type": row["artifact_type"],
            "exists": row["exists"],
            "sha256": row["sha256"],
            "canonical_hash": row.get("canonical_hash"),
            "line_count": row.get("line_count"),
            "size_bytes": row["size_bytes"],
        }
        for row in entries
    ]

    # Optional Keeta anchor receipt augmentation. Informational only: the
    # receipt file is already hashed as a source artifact for tamper
    # evidence; this summary does not alter aggregate_root_hash and a
    # missing/non-qualifying receipt does not affect mirror status.
    keeta_anchor_evidence = summarize_keeta_receipt(ROOT / KEETA_RECEIPT_RELATIVE_PATH)

    return {
        "schema_version": "agent_arena.public_root_hash_mirror.v1",
        "generated_at": generated_at or datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "project": project,
        "environment_label": environment_label,
        "source_artifacts": entries,
        "aggregate_root_hash": canonical_json_hash(aggregate_material),
        "missing_artifacts": missing,
        "warnings": warnings,
        "limitations": LIMITATIONS,
        "safe_claims": SAFE_CLAIMS,
        "forbidden_claims": FORBIDDEN_CLAIMS,
        "keeta_anchor_evidence": keeta_anchor_evidence,
    }


def write_public_root_hash_mirror(payload: dict[str, Any], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
