from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.kernel.artifact_hashing import canonical_json_hash, sha256_file
from agent_arena.proof.keeta_receipt_evidence import summarize_keeta_receipt

ROOT = Path(__file__).resolve().parents[2]

KEETA_RECEIPT_RELATIVE_PATH = "runtime/keeta/anchor_receipts/anchor_receipt_latest.json"

SAFE_CLAIMS = [
    "Independent reviewers can reproduce verifier outputs for included artifacts.",
    "Evidence pack hash verification can detect file drift within the packaged set.",
    "Release profile trust gate status can be independently re-run from documented commands.",
]

FORBIDDEN_CLAIMS = [
    "formal audit certification",
    "trustless verification",
    "decentralized verification",
    "immutable proof",
    "blockchain proof",
    "investment performance verification",
    "production-grade trading verification",
]

LIMITATIONS = [
    "Internal consistency verification does not prove dataset completeness.",
    "Root hash mirror is not immutable anchoring.",
    "Operator trust remains for generation and publication processes.",
    "No external verifier network is provided.",
    "No independent second implementation is provided in this sprint.",
    "This evidence pack is not a production trading certification.",
]

VERIFICATION_COMMANDS = [
    "python3 -m scripts.verify_public_bundle artifacts/public_verifier_bundle",
    "python3 -m scripts.verify_holdout_manifest_precommit",
    "python3 -m scripts.verify_key_registry_root_publication",
    "python3 -m scripts.build_public_root_hash_mirror",
    "python3 -m scripts.validate_institutional_trust_gates --policy-profile release",
    "python3 -m scripts.build_release_profile_trust_gate_summary",
]

EXPECTED_OUTPUTS = {
    "verify_public_bundle": "JSON with status=PASS/FAIL",
    "verify_holdout_manifest_precommit": "JSON with status=PASS/FAIL/WARN",
    "verify_key_registry_root_publication": "JSON with status=PASS/FAIL",
    "build_public_root_hash_mirror": "JSON with status=OK and aggregate_root_hash",
    "validate_institutional_trust_gates_release": "JSON with status=PASS/WARN/FAIL and per-check statuses",
    "build_release_profile_trust_gate_summary": "JSON with release_status matching release trust gate status",
}


@dataclass(frozen=True)
class SourceArtifact:
    name: str
    path: str
    required: bool = True


def default_source_artifacts() -> list[SourceArtifact]:
    return [
        SourceArtifact("public_verifier_bundle_manifest", "artifacts/public_verifier_bundle/bundle_manifest.json"),
        SourceArtifact("public_verifier_bundle_commitments", "artifacts/public_verifier_bundle/commitments.jsonl"),
        SourceArtifact("public_verifier_bundle_reveals", "artifacts/public_verifier_bundle/reveals.jsonl"),
        SourceArtifact("public_verifier_bundle_audits", "artifacts/public_verifier_bundle/commit_reveal_audits.jsonl"),
        SourceArtifact("public_verifier_bundle_keys", "artifacts/public_verifier_bundle/public_keys.json"),
        SourceArtifact("public_verifier_bundle_summary", "artifacts/public_verifier_bundle/verification_summary.json"),
        SourceArtifact("commitments_runtime", "runtime/commit_reveal/commitments_v1.jsonl"),
        SourceArtifact("reveals_runtime", "runtime/commit_reveal/reveals_v1.jsonl"),
        SourceArtifact("holdout_manifest", "runtime/holdout/holdout_manifest_v1.json"),
        SourceArtifact("holdout_manifest_precommit", "runtime/trust/holdout_manifest_precommit_latest.json"),
        SourceArtifact("key_registry_root_publication", "runtime/trust/key_registry_root_publication_latest.json"),
        SourceArtifact("public_root_hash_mirror", "runtime/trust/public_root_hash_mirror_latest.json"),
        SourceArtifact("release_profile_trust_gate_summary", "runtime/trust/release_profile_trust_gate_summary_latest.json"),
        SourceArtifact("reviewer_quickstart_manifest", "runtime/reviewer/reviewer_quickstart_manifest_latest.json"),
        SourceArtifact("reproducibility_checklist_template", "runtime/reviewer/independent_reproducibility_checklist_template_latest.json"),
        SourceArtifact("external_statement_template", "runtime/reviewer/external_reproducibility_statement_template_latest.json"),
        SourceArtifact("keeta_anchor_receipt_latest", "runtime/keeta/anchor_receipts/anchor_receipt_latest.json", required=False),
        SourceArtifact("provenance_graph", "runtime/provenance/artifact_provenance_latest.json", required=False),
        SourceArtifact("leaderboard_split", "runtime/dashboard/leaderboard_split_latest.json", required=False),
    ]


def _utc_now_z() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _ensure_within_root(path: Path) -> Path:
    resolved = path.resolve()
    resolved.relative_to(ROOT)
    return resolved


def _aggregate_hash(included_files: list[dict[str, Any]]) -> str:
    material = [
        {
            "logical_name": row["logical_name"],
            "pack_relative_path": row["pack_relative_path"],
            "source_relative_path": row["source_relative_path"],
            "sha256": row["sha256"],
            "size_bytes": row["size_bytes"],
        }
        for row in sorted(included_files, key=lambda r: (r["pack_relative_path"], r["logical_name"]))
    ]
    return canonical_json_hash(material)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists() or not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _count_jsonl(path: Path) -> int:
    if not path.exists() or not path.is_file():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def _evidence_counts() -> dict[str, Any]:
    verifier_manifest = _read_json(ROOT / "artifacts/public_verifier_bundle/bundle_manifest.json")
    verifier_counts = verifier_manifest.get("included_record_counts")
    verifier_counts = verifier_counts if isinstance(verifier_counts, dict) else {}
    leaderboard_split = _read_json(ROOT / "runtime/dashboard/leaderboard_split_latest.json")
    evidence_pack_files = 0
    return {
        "commitments_checked": int(verifier_counts.get("commitments", _count_jsonl(ROOT / "artifacts/public_verifier_bundle/commitments.jsonl"))),
        "reveals_checked": int(verifier_counts.get("reveals", _count_jsonl(ROOT / "artifacts/public_verifier_bundle/reveals.jsonl"))),
        "audits_checked": int(verifier_counts.get("audits", _count_jsonl(ROOT / "artifacts/public_verifier_bundle/commit_reveal_audits.jsonl"))),
        "runtime_commitments_total": _count_jsonl(ROOT / "runtime/commit_reveal/commitments_v1.jsonl"),
        "runtime_reveals_total": _count_jsonl(ROOT / "runtime/commit_reveal/reveals_v1.jsonl"),
        "rounds": len((verifier_manifest.get("integrity_checks") or {}).get("available_commitment_round_counts", {}))
        if isinstance(verifier_manifest.get("integrity_checks"), dict)
        else 0,
        "agents": _count_agents(ROOT / "artifacts/public_verifier_bundle/reveals.jsonl"),
        "verified_entries": len(leaderboard_split.get("verified_entries", [])) if isinstance(leaderboard_split.get("verified_entries"), list) else 0,
        "experimental_entries": len(leaderboard_split.get("experimental_entries", [])) if isinstance(leaderboard_split.get("experimental_entries"), list) else 0,
        "evidence_pack_files": evidence_pack_files,
        "public_verifier_bundle_hash": verifier_manifest.get("bundle_hash"),
    }


def _count_agents(reveals_path: Path) -> int:
    agents: set[str] = set()
    if not reveals_path.exists():
        return 0
    for line in reveals_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and isinstance(row.get("agent_id"), str):
            agents.add(row["agent_id"])
    return len(agents)


def build_evidence_pack(
    *,
    output_dir: Path,
    evidence_pack_id: str = "anvianta-reviewer-evidence-pack-v1",
    generated_at: str | None = None,
    source_artifacts: list[SourceArtifact] | None = None,
) -> dict[str, Any]:
    artifacts = source_artifacts or default_source_artifacts()
    out = _ensure_within_root(output_dir)
    artifacts_dir = out / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    included_files: list[dict[str, Any]] = []
    source_entries: list[dict[str, Any]] = []
    missing_files: list[dict[str, Any]] = []

    for item in sorted(artifacts, key=lambda x: (x.path, x.name)):
        src = _ensure_within_root(ROOT / item.path)
        entry = {
            "logical_name": item.name,
            "source_relative_path": item.path,
            "required": item.required,
            "exists": src.exists() and src.is_file(),
        }
        source_entries.append(entry)

        if not src.exists() or not src.is_file():
            missing_files.append(
                {
                    "logical_name": item.name,
                    "source_relative_path": item.path,
                    "required": item.required,
                    "reason": "missing",
                }
            )
            continue

        target = artifacts_dir / item.path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
        rel = target.relative_to(out)
        included_files.append(
            {
                "logical_name": item.name,
                "source_relative_path": item.path,
                "pack_relative_path": str(rel),
                "sha256": sha256_file(target),
                "size_bytes": target.stat().st_size,
            }
        )

    aggregate = _aggregate_hash(included_files)
    has_missing_required = any(row["required"] for row in missing_files)

    # Optional Keeta anchor receipt augmentation. This never changes the
    # evidence pack PASS/WARN/FAIL status: a missing or non-qualifying
    # receipt simply is not presented as positive evidence.
    keeta_anchor_evidence = summarize_keeta_receipt(ROOT / KEETA_RECEIPT_RELATIVE_PATH)
    evidence_counts = _evidence_counts()
    evidence_counts["evidence_pack_files"] = len(included_files)

    manifest = {
        "schema_version": "agent_arena.reviewer_evidence_pack_manifest.v1",
        "generated_at": generated_at or _utc_now_z(),
        "evidence_pack_id": evidence_pack_id,
        "source_artifacts": source_entries,
        "included_files": included_files,
        "missing_files": missing_files,
        "aggregate_evidence_pack_hash": aggregate,
        "evidence_counts": evidence_counts,
        "verification_commands": VERIFICATION_COMMANDS,
        "expected_outputs": EXPECTED_OUTPUTS,
        "limitations": LIMITATIONS,
        "safe_claims": SAFE_CLAIMS,
        "forbidden_claims": FORBIDDEN_CLAIMS,
        "keeta_anchor_evidence": keeta_anchor_evidence,
        "status": "WARN" if has_missing_required else "PASS",
    }

    manifest_path = out / "evidence_pack_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    readme = out / "README.md"
    readme.write_text(
        "\n".join(
            [
                "# ANVIANTA Reviewer Evidence Pack v1",
                "",
                "This pack supports external reproducibility of verifier outputs for included artifacts.",
                "",
                "## What This Lets A Reviewer Verify",
                f"- Internal consistency checks for `{evidence_counts['commitments_checked']}` commitments, `{evidence_counts['reveals_checked']}` reveals, and `{evidence_counts['audits_checked']}` commit-reveal audits",
                "- Tamper-evidence via per-file SHA-256 and aggregate pack hash",
                "- Release-profile trust gate status from reproducible commands",
                "",
                "## What This Does Not Prove",
                "- Completeness of all possible source data",
                "- Immutable anchoring or blockchain proof",
                "- Decentralized or trustless verification",
                "- Production-grade trading readiness",
                "",
                "## Verification Flow",
                *[f"- `{cmd}`" for cmd in VERIFICATION_COMMANDS],
                "",
                "## PASS/WARN/FAIL Interpretation",
                "- PASS: included files and checks match expected verifier outcomes",
                "- WARN: verification ran but required context/artifacts are missing or incomplete",
                "- FAIL: cryptographic hash mismatch, malformed artifact, or gate failure",
                "",
                "## Aggregate Hash",
                f"- `{aggregate}`",
                "",
                "## Keeta Anchor (Optional Augmentation)",
                *(
                    [
                        "- Keeta testnet receipt is included as optional evidence.",
                        "- SDK-state payload-hash confirmed; SET_INFO block hash recoverable.",
                        f"- payload_hash: `{keeta_anchor_evidence.get('payload_hash')}`",
                        f"- set_info_block_hash: `{keeta_anchor_evidence.get('set_info_block_hash')}`",
                        "- Explorer confirmation is NOT claimed (testnet, SDK-state only).",
                    ]
                    if keeta_anchor_evidence.get("qualifies_as_positive_evidence")
                    else [
                        "- No qualifying Keeta receipt is presented as positive evidence.",
                        "- Reason(s): "
                        + "; ".join(keeta_anchor_evidence.get("reasons", []) or ["n/a"]),
                    ]
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    return {
        "status": "WARN" if has_missing_required else "PASS",
        "manifest_path": str(manifest_path),
        "readme_path": str(readme),
        "evidence_pack_dir": str(out),
        "aggregate_evidence_pack_hash": aggregate,
        "evidence_counts": evidence_counts,
        "missing_required": [row for row in missing_files if row["required"]],
        "keeta_anchor_evidence": keeta_anchor_evidence,
    }


def verify_evidence_pack(*, evidence_pack_dir: Path) -> dict[str, Any]:
    out = evidence_pack_dir.resolve()
    manifest_path = out / "evidence_pack_manifest.json"
    failures: list[str] = []
    warnings: list[str] = []

    if not manifest_path.exists():
        return {
            "schema_version": "agent_arena.reviewer_evidence_pack_verification.v1",
            "status": "FAIL",
            "failures": ["evidence pack manifest missing"],
            "warnings": warnings,
            "checked_manifest_path": str(manifest_path),
        }

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {
            "schema_version": "agent_arena.reviewer_evidence_pack_verification.v1",
            "status": "FAIL",
            "failures": [f"malformed evidence pack manifest: {exc}"],
            "warnings": warnings,
            "checked_manifest_path": str(manifest_path),
        }

    included_files = manifest.get("included_files") if isinstance(manifest, dict) else None
    if not isinstance(included_files, list):
        failures.append("manifest included_files must be a list")
        included_files = []

    for row in included_files:
        if not isinstance(row, dict):
            failures.append("manifest included_files row is not an object")
            continue
        rel = row.get("pack_relative_path")
        expected_hash = row.get("sha256")
        if not isinstance(rel, str) or not isinstance(expected_hash, str):
            failures.append(f"invalid included_files row: {row}")
            continue
        file_path = out / rel
        if not file_path.exists():
            failures.append(f"included file missing: {rel}")
            continue
        actual_hash = sha256_file(file_path)
        if actual_hash != expected_hash:
            failures.append(f"hash mismatch for {rel}: expected={expected_hash} actual={actual_hash}")

    expected_aggregate = manifest.get("aggregate_evidence_pack_hash")
    actual_aggregate = _aggregate_hash([row for row in included_files if isinstance(row, dict)])
    if expected_aggregate != actual_aggregate:
        failures.append(
            f"aggregate hash mismatch: expected={expected_aggregate} actual={actual_aggregate}"
        )

    missing_files = manifest.get("missing_files")
    if isinstance(missing_files, list):
        for row in missing_files:
            if isinstance(row, dict) and row.get("required"):
                warnings.append(f"required source artifact missing during pack build: {row.get('source_relative_path')}")

    status = "FAIL" if failures else ("WARN" if warnings else "PASS")
    return {
        "schema_version": "agent_arena.reviewer_evidence_pack_verification.v1",
        "status": status,
        "failures": failures,
        "warnings": warnings,
        "checked_manifest_path": str(manifest_path),
        "aggregate_evidence_pack_hash": actual_aggregate,
    }
