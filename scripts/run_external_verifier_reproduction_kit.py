#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agent_arena.verifier.public_bundle import verify_bundle as verify_bundle_py
from scripts.build_signature_second_verifier import run_ts_signature_verifier

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BUNDLE = ROOT / "artifacts" / "public_verifier_bundle"
DEFAULT_EVIDENCE_PACK = ROOT / "runtime" / "evidence_packs" / "latest"
DEFAULT_KEETA_RECEIPT = ROOT / "runtime" / "keeta" / "anchor_receipts" / "anchor_receipt_latest.json"
OUT_JSON = ROOT / "runtime" / "reviewer" / "external_verifier_reproduction_latest.json"
OUT_MD = ROOT / "runtime" / "reviewer" / "external_verifier_reproduction_report.md"
MIN_PY = (3, 12)


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _run_ts_bundle_verifier(bundle_dir: Path) -> dict[str, Any]:
    cmd = [
        "npm",
        "--prefix",
        str(ROOT / "keeta_bridge"),
        "run",
        "verify-public-bundle-ts",
        "--silent",
        "--",
        str(bundle_dir),
    ]
    done = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=180)
    if done.returncode not in {0, 1}:
        return {
            "status": "FAIL",
            "checked_counts": {"commitments": 0, "reveals": 0, "audits": 0},
            "failures": [{"reason": "ts_verifier_execution_failed", "returncode": done.returncode}],
        }
    lines = (done.stdout or "").strip().splitlines()
    if not lines:
        return {
            "status": "FAIL",
            "checked_counts": {"commitments": 0, "reveals": 0, "audits": 0},
            "failures": [{"reason": "ts_verifier_no_output"}],
        }
    try:
        return json.loads(lines[-1])
    except json.JSONDecodeError:
        return {
            "status": "FAIL",
            "checked_counts": {"commitments": 0, "reveals": 0, "audits": 0},
            "failures": [{"reason": "ts_verifier_non_json_output"}],
        }


def _compare_verifiers(py: dict[str, Any], ts: dict[str, Any]) -> dict[str, Any]:
    mismatches: list[dict[str, Any]] = []
    if py.get("status") != ts.get("status"):
        mismatches.append({"field": "status", "python": py.get("status"), "typescript": ts.get("status")})
    for field in ("commitments", "reveals", "audits"):
        p = (py.get("checked_counts") or {}).get(field)
        t = (ts.get("checked_counts") or {}).get(field)
        if p != t:
            mismatches.append({"field": f"checked_counts.{field}", "python": p, "typescript": t})
    status = "PASS" if not mismatches and py.get("status") == "PASS" and ts.get("status") == "PASS" else "FAIL"
    return {"status": status, "mismatches": mismatches}


def _optional_public_export_integrity() -> dict[str, Any]:
    cmd = ["python3", "-m", "scripts.validate_public_export_integrity"]
    done = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False, timeout=180)
    if done.returncode not in {0, 1}:
        return {"status": "WARN", "reason": "public_export_integrity_unavailable", "returncode": done.returncode}
    lines = (done.stdout or "").strip().splitlines()
    if not lines:
        return {"status": "WARN", "reason": "public_export_integrity_no_output"}
    try:
        payload = json.loads(lines[-1])
    except json.JSONDecodeError:
        return {"status": "WARN", "reason": "public_export_integrity_non_json_output"}
    return {
        "status": payload.get("status", "WARN"),
        "output_json": payload.get("output_json"),
        "output_md": payload.get("output_md"),
    }


def _verify_evidence_pack(evidence_pack_dir: Path) -> dict[str, Any]:
    required = [
        evidence_pack_dir / "evidence_pack_manifest_latest.json",
        evidence_pack_dir / "evidence_pack_manifest_latest.md",
    ]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        return {
            "status": "WARN",
            "missing_files": missing,
            "evidence_pack_dir": str(evidence_pack_dir),
            "notes": ["Optional evidence pack artifacts are unavailable in this clone."],
        }
    return {
        "status": "PASS",
        "missing_files": [],
        "evidence_pack_dir": str(evidence_pack_dir),
    }


def _summarize_keeta_receipt(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"verification_result": "WARN", "confidence": "LOW", "reasons": [f"receipt_parse_error:{exc}"]}
    result = str(payload.get("verification_result") or "WARN")
    confidence = str(payload.get("confidence") or "LOW")
    reasons = payload.get("reasons")
    return {
        "verification_result": result,
        "confidence": confidence,
        "reasons": reasons if isinstance(reasons, list) else [],
    }


def _assert_python_version() -> None:
    if sys.version_info < MIN_PY:
        required = ".".join(str(v) for v in MIN_PY)
        found = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        raise SystemExit(f"Python {required}+ is required for external verifier reproduction kit. Detected Python {found}.")


def run_external_verifier_reproduction_kit(
    *,
    bundle_dir: Path,
    evidence_pack_dir: Path,
    keeta_receipt_path: Path | None,
    verify_keeta: bool,
    include_public_export_integrity: bool,
) -> dict[str, Any]:
    py = verify_bundle_py(bundle_dir)
    ts = _run_ts_bundle_verifier(bundle_dir)
    parity = _compare_verifiers(py, ts)
    signatures = run_ts_signature_verifier(bundle_dir=bundle_dir)
    evidence = _verify_evidence_pack(evidence_pack_dir=evidence_pack_dir)

    keeta: dict[str, Any] = {
        "status": "SKIPPED",
        "explorer_confirmed": False,
        "notes": ["Optional Keeta receipt check was not requested."],
    }
    if verify_keeta:
        if keeta_receipt_path and keeta_receipt_path.exists():
            summary = _summarize_keeta_receipt(keeta_receipt_path)
            keeta = {
                "status": "PASS" if summary.get("verification_result") == "PASS" else "WARN",
                "verification_result": summary.get("verification_result"),
                "confidence": summary.get("confidence"),
                "explorer_confirmed": False,
                "reasons": summary.get("reasons", []),
            }
        else:
            keeta = {
                "status": "WARN",
                "explorer_confirmed": False,
                "notes": ["Optional Keeta receipt path is missing."],
            }

    export_integrity: dict[str, Any] = {"status": "SKIPPED"}
    if include_public_export_integrity:
        export_integrity = _optional_public_export_integrity()

    required_failures: list[str] = []
    if py.get("status") != "PASS":
        required_failures.append("python_verifier")
    if ts.get("status") != "PASS":
        required_failures.append("typescript_verifier")
    if parity.get("status") != "PASS":
        required_failures.append("verifier_parity")
    if signatures.get("status") not in {"PASS", "WARN", "NOT_APPLICABLE"}:
        required_failures.append("signature_layer")

    warnings_present = any(
        section.get("status") == "WARN"
        for section in (signatures, evidence, keeta, export_integrity)
        if isinstance(section, dict)
    )
    if required_failures:
        final_status = "FAIL"
    elif warnings_present:
        final_status = "PASS_WITH_WARNINGS"
    else:
        final_status = "PASS"

    return {
        "schema_version": "agent_arena.external_verifier_reproduction_kit.v1",
        "generated_at": _now(),
        "status": final_status,
        "bundle_dir": str(bundle_dir),
        "evidence_pack_dir": str(evidence_pack_dir),
        "python_verifier": py,
        "typescript_verifier": ts,
        "verifier_parity": parity,
        "signature_layer": signatures,
        "evidence_pack_integrity": evidence,
        "keeta_receipt_check": keeta,
        "public_export_integrity_check": export_integrity,
        "required_failures": required_failures,
        "limitations": [
            "This reproduction kit checks artifact consistency and reproducibility only.",
            "This does not provide decentralized verification or federation.",
            "explorer_confirmed remains false unless independently verified outside this kit.",
            "No production trading or performance claim is implied.",
        ],
    }


def _render_md(report: dict[str, Any]) -> str:
    lines = [
        "# External Verifier Reproduction Kit Report (V1)",
        "",
        f"- generated_at: `{report['generated_at']}`",
        f"- status: `{report['status']}`",
        "",
        "## Results",
        "",
        f"- Python bundle verifier: `{report['python_verifier'].get('status')}`",
        f"- TypeScript bundle verifier: `{report['typescript_verifier'].get('status')}`",
        f"- Verifier parity: `{report['verifier_parity'].get('status')}`",
        f"- Signature layer: `{report['signature_layer'].get('status')}`",
        f"- Evidence pack integrity: `{report['evidence_pack_integrity'].get('status')}`",
        f"- Optional Keeta receipt check: `{report['keeta_receipt_check'].get('status')}`",
        f"- Optional public export integrity: `{report['public_export_integrity_check'].get('status')}`",
        "",
        "## Conservative Interpretation",
        "",
    ]
    lines.extend([f"- {item}" for item in report.get("limitations", [])])
    return "\n".join(lines) + "\n"


def main() -> int:
    _assert_python_version()
    parser = argparse.ArgumentParser(description="Run external verifier reproduction kit.")
    parser.add_argument("--bundle-dir", type=Path, default=DEFAULT_BUNDLE)
    parser.add_argument("--evidence-pack-dir", type=Path, default=DEFAULT_EVIDENCE_PACK)
    parser.add_argument("--keeta-receipt-path", type=Path, default=DEFAULT_KEETA_RECEIPT)
    parser.add_argument("--verify-keeta", action="store_true")
    parser.add_argument("--include-public-export-integrity", action="store_true")
    parser.add_argument("--out-json", type=Path, default=OUT_JSON)
    parser.add_argument("--out-md", type=Path, default=OUT_MD)
    args = parser.parse_args()

    report = run_external_verifier_reproduction_kit(
        bundle_dir=args.bundle_dir,
        evidence_pack_dir=args.evidence_pack_dir,
        keeta_receipt_path=args.keeta_receipt_path,
        verify_keeta=args.verify_keeta,
        include_public_export_integrity=args.include_public_export_integrity,
    )

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    args.out_md.write_text(_render_md(report), encoding="utf-8")
    print(json.dumps({"status": report["status"], "output_json": str(args.out_json), "output_md": str(args.out_md)}))
    return 0 if report["status"] in {"PASS", "PASS_WITH_WARNINGS"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
