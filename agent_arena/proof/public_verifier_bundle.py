from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from agent_arena.contracts.commit_reveal import DecisionCommitmentV1, DecisionRevealV1
from agent_arena.contracts.commit_reveal_audit import CommitRevealAuditArtifactV1
from agent_arena.contracts.public_verifier_bundle import PublicVerifierBundleManifestV1
from agent_arena.kernel.admission_policy import can_appear_publicly, can_join_verified_leaderboard
from agent_arena.kernel.reward_policy import get_reward_mode
from agent_arena.storage.local_jsonl import LocalFileStorage
from agent_arena.storage.paths import COMMIT_REVEAL_AUDIT_DIR, COMMIT_REVEAL_DIR


def _sha256_bytes(data: bytes) -> str:
    return f"sha256:{hashlib.sha256(data).hexdigest()}"


def _canonical_hash(payload: dict) -> str:
    return _sha256_bytes(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _round_counts(rows: list[DecisionCommitmentV1]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        counts[row.round_id] = counts.get(row.round_id, 0) + 1
    return dict(sorted(counts.items()))


def compute_bundle_hash(manifest: PublicVerifierBundleManifestV1) -> str:
    payload = manifest.model_dump(mode="json")
    payload.pop("created_at", None)
    payload.pop("bundle_hash", None)
    return _canonical_hash(payload)


def _bundle_readme(bundle_id: str) -> str:
    return (
        f"# Public Verifier Bundle {bundle_id}\n\n"
        "## What You Can Verify\n"
        "- Commit/reveal record integrity and matching\n"
        "- Audit artifact consistency\n"
        "- Signed decision verification against bundled public keys\n\n"
        "## Limitations\n"
        "- Operator selected source data\n"
        "- No immutable anchor in this bundle\n"
        "- No independent verifier federation\n"
    )


def build_public_verifier_bundle(
    *,
    round_id: str,
    context_window_id: str | None,
    public_key_registry_path: Path,
    commitments_path: Path = COMMIT_REVEAL_DIR / "commitments_v1.jsonl",
    reveals_path: Path = COMMIT_REVEAL_DIR / "reveals_v1.jsonl",
    audit_dir: Path = COMMIT_REVEAL_AUDIT_DIR,
    verifier_version: str = "v1",
    admission_registry_path: Path | None = None,
) -> tuple[PublicVerifierBundleManifestV1, dict[str, object]]:
    commitments = [DecisionCommitmentV1.model_validate(row) for row in _read_jsonl(commitments_path)]
    reveals = [DecisionRevealV1.model_validate(row) for row in _read_jsonl(reveals_path)]

    filtered_commitments = [
        row for row in commitments if row.round_id == round_id and (context_window_id is None or row.context_window_id == context_window_id)
    ]
    filtered_ids = {row.commitment_id for row in filtered_commitments}
    filtered_reveals = [row for row in reveals if row.commitment_id in filtered_ids]

    audits: list[CommitRevealAuditArtifactV1] = []
    if audit_dir.exists():
        for file in sorted(audit_dir.glob("*.json")):
            artifact = CommitRevealAuditArtifactV1.model_validate(json.loads(file.read_text(encoding="utf-8")))
            if artifact.commitment_id in filtered_ids:
                audits.append(artifact)

    public_keys = json.loads(public_key_registry_path.read_text(encoding="utf-8")) if public_key_registry_path.exists() else {"keys": []}
    admission_registry = (
        json.loads(admission_registry_path.read_text(encoding="utf-8"))
        if admission_registry_path is not None and admission_registry_path.exists()
        else {"profiles": {}}
    )

    source_counts = {
        "commitments_total": len(commitments),
        "reveals_total": len(reveals),
        "audit_files_total": len(list(audit_dir.glob("*.json"))) if audit_dir.exists() else 0,
        "commitment_rounds_total": len({row.round_id for row in commitments}),
    }
    included_counts = {
        "commitments": len(filtered_commitments),
        "reveals": len(filtered_reveals),
        "audits": len(audits),
        "public_keys": len((public_keys.get("keys") or [])),
    }
    expected_counts = {
        "commitments": len(filtered_commitments),
        "reveals": len(filtered_commitments),
        "audits": len(filtered_commitments),
    }
    reveal_ids = {row.commitment_id for row in filtered_reveals}
    audit_ids = {row.commitment_id for row in audits}
    missing_reveals = sorted(filtered_ids - reveal_ids)
    missing_audits = sorted(filtered_ids - audit_ids)
    duplicate_commitment_ids = sorted(
        commitment_id
        for commitment_id in filtered_ids
        if sum(1 for row in filtered_commitments if row.commitment_id == commitment_id) > 1
    )
    integrity_checks = {
        "bundle_empty": len(filtered_commitments) == 0,
        "round_id_requested": round_id,
        "available_commitment_round_counts": _round_counts(commitments),
        "commitment_reveal_parity": len(filtered_commitments) == len(filtered_reveals),
        "commitment_audit_parity": len(filtered_commitments) == len(audits),
        "missing_reveal_commitment_ids": missing_reveals,
        "missing_audit_commitment_ids": missing_audits,
        "duplicate_commitment_ids": duplicate_commitment_ids,
        "expected_vs_actual_counts": {
            "expected": expected_counts,
            "actual": {
                "commitments": len(filtered_commitments),
                "reveals": len(filtered_reveals),
                "audits": len(audits),
            },
        },
    }

    source_hashes = {
        "commitments": _sha256_bytes(json.dumps([row.model_dump(mode="json") for row in filtered_commitments], sort_keys=True).encode("utf-8")),
        "reveals": _sha256_bytes(json.dumps([row.model_dump(mode="json") for row in filtered_reveals], sort_keys=True).encode("utf-8")),
        "audits": _sha256_bytes(json.dumps([row.model_dump(mode="json") for row in audits], sort_keys=True).encode("utf-8")),
        "public_keys": _sha256_bytes(json.dumps(public_keys, sort_keys=True).encode("utf-8")),
    }

    bundle_id = f"public_bundle_{uuid4().hex[:12]}"
    manifest = PublicVerifierBundleManifestV1(
        bundle_id=bundle_id,
        created_at=datetime.now(UTC).replace(microsecond=0),
        round_id=round_id,
        context_window_id=context_window_id,
        source_record_counts=source_counts,
        included_record_counts=included_counts,
        expected_record_counts=expected_counts,
        integrity_checks=integrity_checks,
        source_artifact_hashes=source_hashes,
        bundle_hash="sha256:" + "0" * 64,
        verifier_version=verifier_version,
        warnings=[
            "Bundle is locally produced; verify provenance separately.",
            f"Reward semantics: {get_reward_mode().value} (points-only, non-monetary).",
            "Holdout split enforcement is operator-provided in v1.",
        ],
        limitations=[
            "Operator chooses source data.",
            "No immutable anchor in bundle.",
            "No independent verifier federation.",
            "Holdout dataset attestations are not independently fetched in verifier v1.",
        ],
    )
    manifest = manifest.model_copy(update={"bundle_hash": compute_bundle_hash(manifest)})

    content: dict[str, object] = {
        "bundle_manifest": manifest.model_dump(mode="json"),
        "commitments": [row.model_dump(mode="json") for row in filtered_commitments],
        "reveals": [row.model_dump(mode="json") for row in filtered_reveals],
        "commit_reveal_audits": [row.model_dump(mode="json") for row in audits],
        "public_keys": public_keys,
        "verification_summary": {
            "status": "BUNDLE_EXPORTED",
            "checked_counts": included_counts,
            "source_record_counts": source_counts,
            "expected_record_counts": expected_counts,
            "integrity_checks": integrity_checks,
            "warnings": manifest.warnings,
            "limitations": manifest.limitations,
            "admission_eligibility_snapshot": _build_admission_eligibility_snapshot(admission_registry),
        },
        "README": _bundle_readme(bundle_id),
    }
    return manifest, content


def _build_admission_eligibility_snapshot(admission_registry: dict[str, object]) -> dict[str, object]:
    profiles_raw = admission_registry.get("profiles", {})
    if not isinstance(profiles_raw, dict):
        return {"included": False, "reason": "invalid registry format"}
    verified_eligible = 0
    public_eligible = 0
    total = 0
    for payload in profiles_raw.values():
        if not isinstance(payload, dict):
            continue
        total += 1
        try:
            from agent_arena.contracts.agent_admission import AgentAdmissionProfileV1

            profile = AgentAdmissionProfileV1.model_validate(payload)
        except Exception:
            continue
        if can_join_verified_leaderboard(profile):
            verified_eligible += 1
        if can_appear_publicly(profile):
            public_eligible += 1
    return {
        "included": True,
        "total_profiles": total,
        "verified_eligible_profiles": verified_eligible,
        "public_eligible_profiles": public_eligible,
    }


def write_public_verifier_bundle(*, base_dir: Path, manifest: PublicVerifierBundleManifestV1, content: dict[str, object]) -> Path:
    bundle_dir = base_dir / manifest.bundle_id
    storage = LocalFileStorage(bundle_dir)
    storage.ensure_dir(".")

    for name, key in (
        ("bundle_manifest.json", "bundle_manifest"),
        ("verification_summary.json", "verification_summary"),
        ("public_keys.json", "public_keys"),
    ):
        storage.atomic_write_json(name, content[key])  # type: ignore[index]

    for name, key in (
        ("commitments.jsonl", "commitments"),
        ("reveals.jsonl", "reveals"),
        ("commit_reveal_audits.jsonl", "commit_reveal_audits"),
    ):
        rows = content[key]  # type: ignore[index]
        for row in rows:  # type: ignore[assignment]
            storage.append_jsonl(name, row)

    (bundle_dir / "README.md").write_text(str(content["README"]) + "\n", encoding="utf-8")
    return bundle_dir
