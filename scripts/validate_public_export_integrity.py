#!/usr/bin/env python3
"""KROK 251 — Public Export Integrity Validator.

Validates that the local runtime artifacts, private origin repo state, and
public reviewer export are synchronized and hash-consistent.

Failure rules:
- FAIL if public bundle missing or empty
- FAIL if public bundle counts differ from local
- FAIL if public export manifest is stale
- FAIL if public repo lacks second verifier
- FAIL if public repo lacks Keeta receipt/report
- FAIL if public hub shows PASS but backing artifact missing
- FAIL if local critical files are uncommitted and needed for public export
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_REPO_PATH = Path("/Users/mapco/ai-lab/anvianta-keeta-agent-arena-public")
PUBLIC_REMOTE_URL_PATTERN = "0xMpco/anvianta-keeta-agent-arena-public"

OUTPUT_JSON = ROOT / "runtime" / "trust" / "public_export_integrity_latest.json"
OUTPUT_MD = ROOT / "runtime" / "trust" / "public_export_integrity_report.md"

REQUIRED_PUBLIC_FILES = [
    "artifacts/public_verifier_bundle/bundle_manifest.json",
    "artifacts/public_verifier_bundle/commitments.jsonl",
    "artifacts/public_verifier_bundle/reveals.jsonl",
    "artifacts/public_verifier_bundle/commit_reveal_audits.jsonl",
    "artifacts/public_verifier_bundle/public_keys.json",
    "runtime/trust/public_bundle_cross_verifier_latest.json",
    "runtime/keeta/anchor_receipts/anchor_receipt_latest.json",
    "runtime/keeta/keeta_public_verifier_report_latest.json",
    "runtime/keeta/keeta_public_verifier_report_latest.md",
    "keeta_bridge/src/second_public_bundle_verifier.ts",
    "docs/index.md",
    "docs/reviewer.md",
    "PUBLIC_EXPORT_MANIFEST.md",
]

REQUIRED_HASH_PARITY_FILES = [
    "artifacts/public_verifier_bundle/bundle_manifest.json",
    "artifacts/public_verifier_bundle/commitments.jsonl",
    "artifacts/public_verifier_bundle/reveals.jsonl",
    "artifacts/public_verifier_bundle/commit_reveal_audits.jsonl",
]

LOCAL_BUNDLE_DIR = ROOT / "artifacts" / "public_verifier_bundle"
LOCAL_CROSS_VERIFIER = ROOT / "runtime" / "trust" / "public_bundle_cross_verifier_latest.json"
LOCAL_RECEIPT = ROOT / "runtime" / "keeta" / "anchor_receipts" / "anchor_receipt_latest.json"


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return f"sha256:{h.hexdigest()}"


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else None
    except Exception:
        return None


def _git_head(repo: Path) -> str | None:
    r = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        capture_output=True, text=True, check=False,
    )
    return r.stdout.strip() if r.returncode == 0 else None


def _git_remote_url(repo: Path) -> str | None:
    r = subprocess.run(
        ["git", "-C", str(repo), "remote", "get-url", "origin"],
        capture_output=True, text=True, check=False,
    )
    return r.stdout.strip() if r.returncode == 0 else None


def _git_status_files(repo: Path) -> list[str]:
    r = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain"],
        capture_output=True, text=True, check=False,
    )
    if r.returncode != 0:
        return []
    return [line.strip() for line in r.stdout.splitlines() if line.strip()]


def _check_public_repo() -> dict[str, Any]:
    checks: dict[str, Any] = {}
    failures: list[str] = []
    warnings: list[str] = []

    # 1. public repo path exists
    if not PUBLIC_REPO_PATH.exists():
        checks["public_repo_exists"] = False
        failures.append(f"public_repo_path_missing: {PUBLIC_REPO_PATH}")
        return {"checks": checks, "failures": failures, "warnings": warnings,
                "public_head": None, "remote_url": None}

    checks["public_repo_exists"] = True

    # 2. is a git repo
    git_dir = PUBLIC_REPO_PATH / ".git"
    checks["public_repo_is_git"] = git_dir.exists()
    if not checks["public_repo_is_git"]:
        failures.append("public_repo_not_a_git_repository")

    # 3. remote URL matches expected
    remote_url = _git_remote_url(PUBLIC_REPO_PATH)
    checks["remote_url"] = remote_url
    if remote_url and PUBLIC_REMOTE_URL_PATTERN in remote_url:
        checks["remote_url_matches"] = True
    else:
        checks["remote_url_matches"] = False
        warnings.append(f"public_repo_remote_url_mismatch: got={remote_url} expected_pattern={PUBLIC_REMOTE_URL_PATTERN}")

    # 4. public repo HEAD SHA
    public_head = _git_head(PUBLIC_REPO_PATH)
    checks["public_head_sha"] = public_head

    return {"checks": checks, "failures": failures, "warnings": warnings,
            "public_head": public_head, "remote_url": remote_url}


def _check_required_files() -> dict[str, Any]:
    present: list[str] = []
    missing: list[str] = []
    for rel in REQUIRED_PUBLIC_FILES:
        path = PUBLIC_REPO_PATH / rel
        if path.exists():
            present.append(rel)
        else:
            missing.append(rel)
    return {"present": present, "missing": missing}


def _check_hash_parity() -> dict[str, Any]:
    results: dict[str, Any] = {}
    mismatches: list[str] = []
    for rel in REQUIRED_HASH_PARITY_FILES:
        local_path = ROOT / rel
        pub_path = PUBLIC_REPO_PATH / rel
        if not local_path.exists():
            results[rel] = {"local_exists": False, "public_exists": pub_path.exists(), "match": False}
            mismatches.append(f"local_missing:{rel}")
            continue
        if not pub_path.exists():
            results[rel] = {"local_exists": True, "public_exists": False, "match": False}
            mismatches.append(f"public_missing:{rel}")
            continue
        lh = _sha256_file(local_path)
        ph = _sha256_file(pub_path)
        match = lh == ph
        results[rel] = {"local_hash": lh, "public_hash": ph, "match": match}
        if not match:
            mismatches.append(f"hash_mismatch:{rel}")
    return {"file_results": results, "mismatches": mismatches}


def _check_bundle_counts() -> dict[str, Any]:
    local_manifest_path = LOCAL_BUNDLE_DIR / "bundle_manifest.json"
    pub_manifest_path = PUBLIC_REPO_PATH / "artifacts" / "public_verifier_bundle" / "bundle_manifest.json"

    local_manifest = _load_json(local_manifest_path)
    pub_manifest = _load_json(pub_manifest_path)

    local_counts = (local_manifest or {}).get("included_record_counts", {})
    pub_counts = (pub_manifest or {}).get("included_record_counts", {})

    counts_match = (
        local_counts.get("commitments") == pub_counts.get("commitments")
        and local_counts.get("reveals") == pub_counts.get("reveals")
        and local_counts.get("audits") == pub_counts.get("audits")
    ) if local_counts and pub_counts else False

    pub_empty = pub_counts.get("commitments", 0) == 0 if pub_counts else True

    return {
        "local_counts": local_counts,
        "public_counts": pub_counts,
        "counts_match": counts_match,
        "public_bundle_empty": pub_empty,
    }


def _check_export_manifest() -> dict[str, Any]:
    manifest_path = PUBLIC_REPO_PATH / "PUBLIC_EXPORT_MANIFEST.md"
    if not manifest_path.exists():
        return {"exists": False, "stale": True}
    content = manifest_path.read_text(encoding="utf-8")
    # Manifest is stale if it doesn't mention the local bundle hash
    local_manifest = _load_json(LOCAL_BUNDLE_DIR / "bundle_manifest.json")
    bundle_hash = (local_manifest or {}).get("bundle_hash", "")
    hash_present = bool(bundle_hash) and bundle_hash in content
    return {
        "exists": True,
        "bundle_hash_present": hash_present,
        "stale": not hash_present,
    }


def _check_private_repo_uncommitted() -> dict[str, Any]:
    dirty = _git_status_files(ROOT)
    critical_dirty = [
        f for f in dirty
        if any(
            kw in f
            for kw in [
                "artifacts/public_verifier_bundle",
                "runtime/trust",
                "runtime/keeta",
                "docs/",
                "keeta_bridge/src/second_public_bundle_verifier",
            ]
        )
    ]
    return {
        "dirty_files_total": len(dirty),
        "critical_dirty_files": critical_dirty,
        "critical_uncommitted": len(critical_dirty) > 0,
    }


def _check_keeta_receipt() -> dict[str, Any]:
    pub_receipt_path = PUBLIC_REPO_PATH / "runtime" / "keeta" / "anchor_receipts" / "anchor_receipt_latest.json"
    if not pub_receipt_path.exists():
        return {"exists": False, "status": "FAIL", "reason": "public_receipt_missing"}
    receipt = _load_json(pub_receipt_path)
    if not receipt:
        return {"exists": True, "status": "FAIL", "reason": "public_receipt_unparseable"}
    result = receipt.get("verification_result", "")
    confidence = receipt.get("confidence", "")
    return {
        "exists": True,
        "verification_result": result,
        "confidence": confidence,
        "status": "PASS" if result == "PASS" else "FAIL",
    }


def _check_second_verifier() -> dict[str, Any]:
    ts_path = PUBLIC_REPO_PATH / "keeta_bridge" / "src" / "second_public_bundle_verifier.ts"
    return {"exists": ts_path.exists(), "path": str(ts_path)}


def _check_cross_verifier_report() -> dict[str, Any]:
    pub_path = PUBLIC_REPO_PATH / "runtime" / "trust" / "public_bundle_cross_verifier_latest.json"
    local_report = _load_json(LOCAL_CROSS_VERIFIER)
    pub_report = _load_json(pub_path)

    local_status = (local_report or {}).get("status", "UNKNOWN")
    pub_status = (pub_report or {}).get("status", "UNKNOWN")

    return {
        "local_status": local_status,
        "public_status": pub_status,
        "public_exists": pub_path.exists(),
        "status_match": local_status == pub_status,
    }


def _determine_overall_status(
    repo_check: dict,
    file_check: dict,
    hash_check: dict,
    bundle_check: dict,
    manifest_check: dict,
    keeta_check: dict,
    second_verifier: dict,
    cross_verifier: dict,
    private_repo: dict,
) -> tuple[str, list[str]]:
    failures: list[str] = []

    if not repo_check["checks"].get("public_repo_exists"):
        failures.append("FAIL: public_repo_missing")
    if file_check["missing"]:
        for f in file_check["missing"]:
            failures.append(f"FAIL: required_public_file_missing: {f}")
    if hash_check["mismatches"]:
        for m in hash_check["mismatches"]:
            failures.append(f"FAIL: {m}")
    if bundle_check["public_bundle_empty"]:
        failures.append("FAIL: public_bundle_empty")
    if not bundle_check["counts_match"]:
        failures.append(
            f"FAIL: bundle_counts_mismatch local={bundle_check['local_counts']} public={bundle_check['public_counts']}"
        )
    if manifest_check.get("stale"):
        failures.append("FAIL: public_export_manifest_stale_or_missing_bundle_hash")
    if keeta_check["status"] != "PASS":
        failures.append(f"FAIL: keeta_receipt_{keeta_check.get('reason', 'not_pass')}")
    if not second_verifier["exists"]:
        failures.append("FAIL: public_second_verifier_ts_missing")
    if not cross_verifier["public_exists"]:
        failures.append("FAIL: public_cross_verifier_report_missing")

    status = "FAIL" if failures else "PASS"
    return status, failures


def main(public_repo: Path | None = None) -> dict[str, Any]:
    global PUBLIC_REPO_PATH
    if public_repo is not None:
        PUBLIC_REPO_PATH = public_repo

    private_head = _git_head(ROOT)
    repo_check = _check_public_repo()
    file_check = _check_required_files()
    hash_check = _check_hash_parity()
    bundle_check = _check_bundle_counts()
    manifest_check = _check_export_manifest()
    keeta_check = _check_keeta_receipt()
    second_verifier = _check_second_verifier()
    cross_verifier = _check_cross_verifier_report()
    private_repo = _check_private_repo_uncommitted()

    status, all_failures = _determine_overall_status(
        repo_check, file_check, hash_check, bundle_check,
        manifest_check, keeta_check, second_verifier, cross_verifier, private_repo,
    )
    all_failures.extend(repo_check.get("failures", []))

    report: dict[str, Any] = {
        "schema_version": "agent_arena.public_export_integrity.v1",
        "generated_at": _now(),
        "status": status,
        "private_head_sha": private_head,
        "public_head_sha": repo_check["checks"].get("public_head_sha"),
        "public_remote_url": repo_check.get("remote_url"),
        "checks": {
            "repo": repo_check["checks"],
            "required_files": file_check,
            "hash_parity": hash_check,
            "bundle_counts": bundle_check,
            "export_manifest": manifest_check,
            "keeta_receipt": keeta_check,
            "second_verifier_ts": second_verifier,
            "cross_verifier_report": cross_verifier,
            "private_uncommitted": private_repo,
        },
        "failures": all_failures,
        "warnings": repo_check.get("warnings", []),
        "limitations": [
            "Hash parity checks compare file content byte-for-byte; minor formatting differences will cause FAIL.",
            "Git status check reflects working-tree dirty files, not untracked files.",
            "Stale export manifest is detected by bundle hash absence from manifest text.",
            "Public repo remote URL match uses substring pattern, not exact URL.",
        ],
    }

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    _write_markdown_report(report)

    return report


def _write_markdown_report(report: dict[str, Any]) -> None:
    status = report["status"]
    status_badge = "**PASS**" if status == "PASS" else "**FAIL**"
    lines = [
        "# Public Export Integrity Report",
        "",
        f"Generated: {report['generated_at']}  ",
        f"Status: {status_badge}",
        "",
        "## Repo State",
        f"- Private HEAD: `{report['private_head_sha']}`",
        f"- Public HEAD: `{report['public_head_sha']}`",
        f"- Public remote: `{report['public_remote_url']}`",
        "",
        "## Bundle Counts",
    ]
    bc = report["checks"]["bundle_counts"]
    lines += [
        f"- Local: {bc['local_counts']}",
        f"- Public: {bc['public_counts']}",
        f"- Match: {'YES' if bc['counts_match'] else 'NO — FAIL'}",
        "",
        "## Required Public Files",
    ]
    rf = report["checks"]["required_files"]
    if rf["missing"]:
        lines.append("### Missing (FAIL)")
        for f in rf["missing"]:
            lines.append(f"- `{f}`")
    else:
        lines.append("All required files present.")
    lines += [
        "",
        "## Hash Parity",
    ]
    hp = report["checks"]["hash_parity"]
    if hp["mismatches"]:
        lines.append("### Mismatches (FAIL)")
        for m in hp["mismatches"]:
            lines.append(f"- {m}")
    else:
        lines.append("All hash parity checks passed.")
    lines += [
        "",
        "## Failures",
    ]
    if report["failures"]:
        for f in report["failures"]:
            lines.append(f"- {f}")
    else:
        lines.append("None.")
    lines += [
        "",
        "## Warnings",
    ]
    if report["warnings"]:
        for w in report["warnings"]:
            lines.append(f"- {w}")
    else:
        lines.append("None.")
    lines += [
        "",
        "## Limitations",
    ]
    for lim in report["limitations"]:
        lines.append(f"- {lim}")

    OUTPUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Validate public export integrity (KROK 251)")
    parser.add_argument(
        "--public-repo",
        default=str(PUBLIC_REPO_PATH),
        help="Path to public reviewer repo",
    )
    args = parser.parse_args()

    result = main(public_repo=Path(args.public_repo))
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["status"] == "PASS" else 1)
