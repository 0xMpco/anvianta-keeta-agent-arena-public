#!/usr/bin/env python3
"""KROK 255 — Public Reviewer Reproducibility Freeze.

Aggregates all validators and produces a single freeze artifact that says
`ready_for_external_review=true` only if the public repo contains all required
artifacts and all validators PASS/WARN (with explicit WARN notation).

Freeze policy after KROK 255:
- Allowed: bugfixes, link fixes, deploy fixes, copy corrections
- Disallowed: new major features, unvalidated claims, new PASS without backing artifact
"""
from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_REPO = Path("/Users/mapco/ai-lab/anvianta-keeta-agent-arena-public")
PUBLIC_GITHUB_PAGES = "https://0xmpco.github.io/anvianta-keeta-agent-arena-public/"
PUBLIC_REPO_URL = "https://github.com/0xMpco/anvianta-keeta-agent-arena-public"

OUTPUT_JSON = ROOT / "runtime" / "submission" / "public_reviewer_reproducibility_freeze_latest.json"
OUTPUT_MD = ROOT / "runtime" / "submission" / "public_reviewer_reproducibility_freeze_report.md"


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _load(path: Path) -> dict[str, Any] | None:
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


def _check_private_pushed() -> dict[str, Any]:
    r = subprocess.run(
        ["git", "-C", str(ROOT), "status", "--short"],
        capture_output=True, text=True, check=False,
    )
    dirty = [l.strip() for l in (r.stdout or "").splitlines() if l.strip()]
    ahead_r = subprocess.run(
        ["git", "-C", str(ROOT), "rev-list", "--count", "@{u}..HEAD"],
        capture_output=True, text=True, check=False,
    )
    commits_ahead = 0
    if ahead_r.returncode == 0:
        try:
            commits_ahead = int(ahead_r.stdout.strip())
        except ValueError:
            commits_ahead = -1

    return {
        "dirty_files": len(dirty),
        "commits_ahead_of_remote": commits_ahead,
        "considered_pushed": commits_ahead == 0,
    }


def _check_public_pushed() -> dict[str, Any]:
    if not PUBLIC_REPO.exists():
        return {"exists": False, "considered_pushed": False}
    head = _git_head(PUBLIC_REPO)
    r = subprocess.run(
        ["git", "-C", str(PUBLIC_REPO), "rev-list", "--count", "@{u}..HEAD"],
        capture_output=True, text=True, check=False,
    )
    commits_ahead = 0
    if r.returncode == 0:
        try:
            commits_ahead = int(r.stdout.strip())
        except ValueError:
            commits_ahead = -1

    # If no upstream tracked, check if any new commits since last fetch
    return {
        "exists": True,
        "head_sha": head,
        "commits_ahead_of_remote": commits_ahead,
        "considered_pushed": commits_ahead == 0,
    }


def _check_public_pages() -> dict[str, Any]:
    try:
        r = subprocess.run(
            ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "10", PUBLIC_GITHUB_PAGES],
            capture_output=True, text=True, check=False, timeout=15,
        )
        code = int((r.stdout or "").strip()) if r.stdout else 0
        return {"url": PUBLIC_GITHUB_PAGES, "http_code": code, "resolves": 200 <= code < 400}
    except Exception as exc:
        return {"url": PUBLIC_GITHUB_PAGES, "http_code": 0, "resolves": False, "error": str(exc)}


def _run_public_export_integrity() -> dict[str, Any]:
    from scripts.validate_public_export_integrity import main as pei_main
    return pei_main(public_repo=PUBLIC_REPO)


def _run_release_trust_gate() -> dict[str, Any]:
    report = _load(ROOT / "runtime" / "trust" / "release_profile_trust_gate_summary_latest.json") or {}
    return {"status": report.get("status", "UNKNOWN"), "source": "release_profile_trust_gate_summary_latest.json"}


def _run_evidence_pack() -> dict[str, Any]:
    report = _load(ROOT / "runtime" / "evidence_packs" / "latest" / "evidence_pack_manifest.json") or {}
    return {"status": report.get("status", "UNKNOWN"), "source": "evidence_packs/latest/evidence_pack_manifest.json"}


def _run_python_verifier() -> dict[str, Any]:
    from agent_arena.verifier.public_bundle import verify_bundle
    bundle_dir = ROOT / "artifacts" / "public_verifier_bundle"
    result = verify_bundle(bundle_dir)
    return {
        "status": result.get("status", "UNKNOWN"),
        "checked_counts": result.get("checked_counts", {}),
        "source": "artifacts/public_verifier_bundle",
    }


def _run_ts_verifier() -> dict[str, Any]:
    from scripts.compare_public_bundle_verifiers import build_comparison
    result = build_comparison(ROOT / "artifacts" / "public_verifier_bundle")
    return {
        "status": result.get("status", "UNKNOWN"),
        "python_status": (result.get("python_verifier") or {}).get("status"),
        "ts_status": (result.get("ts_verifier") or {}).get("status"),
        "source": "runtime/trust/public_bundle_cross_verifier_latest.json",
    }


def _run_signature_verifier() -> dict[str, Any]:
    report = _load(ROOT / "runtime" / "trust" / "signature_second_verifier_latest.json") or {}
    return {
        "status": report.get("status", "NOT_FOUND"),
        "signatures_checked": report.get("signatures_checked", 0),
        "unsigned_legacy_demo_count": report.get("unsigned_legacy_demo_count", 0),
        "warnings": report.get("warnings", []),
        "source": "runtime/trust/signature_second_verifier_latest.json",
    }


def _run_keeta_verifier() -> dict[str, Any]:
    from agent_arena.proof.keeta_receipt_evidence import summarize_keeta_receipt
    receipt_path = ROOT / "runtime" / "keeta" / "anchor_receipts" / "anchor_receipt_latest.json"
    summary = summarize_keeta_receipt(receipt_path)
    return {
        "status": "PASS" if summary.get("qualifies_as_positive_evidence") else "FAIL",
        "qualifies_as_positive_evidence": summary.get("qualifies_as_positive_evidence"),
        "explorer_confirmed": summary.get("receipt", {}).get("explorer_confirmed", False),
        "source": "runtime/keeta/anchor_receipts/anchor_receipt_latest.json",
    }


def _check_forbidden_claims() -> dict[str, Any]:
    try:
        from scripts.validate_truthful_terminology import main as truthful_main
        ok = truthful_main() == 0
        return {"status": "PASS" if ok else "FAIL", "source": "validate_truthful_terminology"}
    except Exception as exc:
        return {"status": "WARN", "error": str(exc)}


def _check_public_bundle_counts() -> dict[str, Any]:
    pub_manifest = _load(PUBLIC_REPO / "artifacts" / "public_verifier_bundle" / "bundle_manifest.json")
    if not pub_manifest:
        return {"status": "FAIL", "reason": "public_bundle_manifest_missing"}
    counts = pub_manifest.get("included_record_counts", {})
    non_empty = counts.get("commitments", 0) > 0
    correct_408 = counts.get("commitments") == 408
    return {
        "status": "PASS" if (non_empty and correct_408) else "FAIL",
        "counts": counts,
        "non_empty": non_empty,
        "correct_408": correct_408,
    }


def _determine_freeze_status(checks: dict[str, Any]) -> tuple[str, bool, list[str]]:
    blocking_failures: list[str] = []

    def require_pass(key: str, label: str) -> None:
        s = checks.get(key, {}).get("status", "UNKNOWN")
        if s not in {"PASS", "WARN"}:
            blocking_failures.append(f"{label}: {s}")

    def require_exact_pass(key: str, label: str) -> None:
        s = checks.get(key, {}).get("status", "UNKNOWN")
        if s != "PASS":
            blocking_failures.append(f"{label}: {s}")

    require_exact_pass("release_trust_gate", "release_trust_gate")
    require_exact_pass("evidence_pack", "evidence_pack")
    require_exact_pass("python_verifier", "python_verifier")
    require_exact_pass("ts_cross_verifier", "ts_cross_verifier")
    require_exact_pass("public_export_integrity", "public_export_integrity")
    require_exact_pass("keeta_verifier", "keeta_verifier")
    require_exact_pass("public_bundle_counts", "public_bundle_counts")
    require_exact_pass("forbidden_claims", "forbidden_claims")

    # Signature verifier: WARN is acceptable (demo bundle is unsigned)
    require_pass("signature_verifier", "signature_verifier")

    # explorer_confirmed must be False
    kv = checks.get("keeta_verifier", {})
    if kv.get("explorer_confirmed", True):
        blocking_failures.append("keeta_explorer_confirmed_must_be_false")

    ready = len(blocking_failures) == 0
    status = "PASS" if ready else "FAIL"
    return status, ready, blocking_failures


def main() -> dict[str, Any]:
    # Run all checks
    private_pushed = _check_private_pushed()
    public_pushed = _check_public_pushed()
    public_pages = _check_public_pages()

    release_gate = _run_release_trust_gate()
    evidence_pack = _run_evidence_pack()
    python_verifier = _run_python_verifier()
    ts_cross_verifier = _run_ts_verifier()
    signature_verifier = _run_signature_verifier()
    keeta_verifier = _run_keeta_verifier()
    public_export_integrity = _run_public_export_integrity()
    forbidden_claims = _check_forbidden_claims()
    public_bundle_counts = _check_public_bundle_counts()

    checks = {
        "private_pushed": private_pushed,
        "public_pushed": public_pushed,
        "public_pages": public_pages,
        "release_trust_gate": release_gate,
        "evidence_pack": evidence_pack,
        "python_verifier": python_verifier,
        "ts_cross_verifier": ts_cross_verifier,
        "signature_verifier": signature_verifier,
        "keeta_verifier": keeta_verifier,
        "public_export_integrity": public_export_integrity,
        "forbidden_claims": forbidden_claims,
        "public_bundle_counts": public_bundle_counts,
    }

    status, ready, failures = _determine_freeze_status(checks)

    private_head = _git_head(ROOT)
    public_head = public_pushed.get("head_sha")

    report: dict[str, Any] = {
        "schema_version": "agent_arena.public_reviewer_reproducibility_freeze.v1",
        "generated_at": _now(),
        "status": status,
        "ready_for_external_review": ready,
        "explorer_confirmed": False,
        "private_head_sha": private_head,
        "public_head_sha": public_head,
        "public_repo_url": PUBLIC_REPO_URL,
        "public_github_pages": PUBLIC_GITHUB_PAGES,
        "checks": checks,
        "blocking_failures": failures,
        "freeze_policy": {
            "active": True,
            "freeze_krok": 255,
            "allowed_changes": ["bugfixes", "link_fixes", "deploy_fixes", "copy_corrections"],
            "disallowed_changes": [
                "new_major_features",
                "unvalidated_claims",
                "new_pass_without_backing_artifact",
            ],
        },
        "reviewer_commands": [
            "git clone https://github.com/0xMpco/anvianta-keeta-agent-arena-public.git",
            "cd anvianta-keeta-agent-arena-public",
            "python -m venv .venv && source .venv/bin/activate && pip install -e .",
            "python -m scripts.verify_public_bundle artifacts/public_verifier_bundle",
            "cd keeta_bridge && npm ci && npm run verify-public-bundle-ts -- ../artifacts/public_verifier_bundle && cd ..",
            "npm --prefix keeta_bridge run verify-signatures-ts -- artifacts/public_verifier_bundle",
            "cat runtime/trust/public_bundle_cross_verifier_latest.json | python -m json.tool",
            "cat runtime/keeta/anchor_receipts/anchor_receipt_latest.json | python -m json.tool",
            "cat runtime/evidence_packs/latest/evidence_pack_manifest.json | python -m json.tool",
            "cat runtime/trust/signature_second_verifier_latest.json | python -m json.tool",
            "cat docs/index.md",
            "cat ANVIANTA_White_Paper_v2.1.docx  # open in Word/LibreOffice",
            "cat docs/verifier/KROK_254_INDEPENDENT_SIGNATURE_VERIFICATION_LAYER.md",
        ],
        "limitations": [
            "explorer_confirmed=false: Keeta evidence is SDK-state only, not block-confirmed.",
            "Signature verifier is WARN: demo bundle records are legacy unsigned.",
            "Public pages check is network-dependent; may fail in offline environments.",
            "Private repo push check assumes remote tracking branch is configured.",
            "Operator-run infrastructure: no independent data feed or verifier federation.",
        ],
    }

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    _write_markdown_report(report)

    return report


def _write_markdown_report(report: dict[str, Any]) -> None:
    status = report["status"]
    ready = report["ready_for_external_review"]
    lines = [
        "# Public Reviewer Reproducibility Freeze Report (KROK 255)",
        "",
        f"Generated: {report['generated_at']}  ",
        f"Status: **{status}**  ",
        f"Ready for external review: **{'YES' if ready else 'NO'}**",
        "",
        "## Repo State",
        f"- Private HEAD: `{report['private_head_sha']}`",
        f"- Public HEAD: `{report['public_head_sha']}`",
        f"- Public repo: {report['public_repo_url']}",
        f"- GitHub Pages: {report['public_github_pages']}",
        f"- explorer_confirmed: **false**",
        "",
        "## Check Results",
    ]
    for key, val in report["checks"].items():
        s = val.get("status", "N/A") if isinstance(val, dict) else "N/A"
        lines.append(f"- {key}: **{s}**")
    lines += [
        "",
        "## Blocking Failures",
    ]
    if report["blocking_failures"]:
        for f in report["blocking_failures"]:
            lines.append(f"- {f}")
    else:
        lines.append("None.")
    lines += [
        "",
        "## Freeze Policy",
        "**Active** since KROK 255.",
        "- Allowed: bugfixes, link fixes, deploy fixes, copy corrections",
        "- Disallowed: new major features, unvalidated claims, new PASS badge without backing artifact",
        "",
        "## Reviewer Commands",
        "",
        "```bash",
    ]
    for cmd in report["reviewer_commands"]:
        lines.append(cmd)
    lines += [
        "```",
        "",
        "## Limitations",
    ]
    for lim in report["limitations"]:
        lines.append(f"- {lim}")
    OUTPUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    import sys
    result = main()
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["ready_for_external_review"] else 1)
