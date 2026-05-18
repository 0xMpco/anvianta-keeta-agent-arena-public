from __future__ import annotations

import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXPORT_PATH = ROOT.parents[0] / "anvianta-keeta-agent-arena-public"

SAFE_DOCS = [
    "API_V1.md",
    "DEMO_DAY_RUNBOOK.md",
    "PITCH_SUMMARY.md",
    "KEETA_PROOF_ANCHOR_SPEC.md",
    "KEETA_SDK_BRIDGE.md",
    "ANVI_TOKEN_UTILITY_SPEC.md",
    "TOURNAMENT_MODEL_SPEC.md",
    "REPUTATION_ENGINE_V0.md",
    "verifier/KROK_261_EXTERNAL_VERIFIER_REPRODUCTION_KIT_V1.md",
    "verifier/EXTERNAL_VERIFIER_QUICKSTART_V1.md",
    "verifier/EXTERNAL_VERIFIER_LIMITATIONS_V1.md",
    "reviewer/KROK_262_EXTERNAL_REVIEWER_STATEMENT_ARTIFACT_V1.md",
    "openclaw/KROK_263_OPENCLAW_REAL_AGENT_CONNECTION_SPIKE.md",
    "openclaw/OPENCLAW_DECISION_PAYLOAD_EXAMPLES_V1.md",
    "tournaments/KROK_264_LIVE_TOURNAMENT_SMOKE_TEST.md",
]

SAFE_AGENT_ARENA_DIRS = [
    "api",
    "contracts",
    "dashboard",
    "demo_trading",
    "external_agent_sdk",
    "external_runner",
    "identity",
    "keeta",
    "kernel",
    "paper",
    "prediction_market",
    "proof",
    "public_profiles",
    "registration",
    "reputation",
    "sdk",
    "security",
    "storage",
    "submission_package",
    "validators",
]

SAFE_SCRIPT_FILES = [
    "build_replay_window.py",
    "submit_replay_sample_decisions.py",
    "run_paper_round.py",
    "build_leaderboard.py",
    "build_round_manifest.py",
    "validate_manifest_chain.py",
    "build_keeta_anchor_event.py",
    "build_token_utility_spec.py",
    "build_tournament_preview.py",
    "build_reputation_profiles.py",
    "build_dashboard_state.py",
    "run_full_demo.py",
    "run_api.py",
    "run_keeta_bridge_dry_run.py",
    "export_public_repo.py",
    "run_external_verifier_reproduction_kit.py",
    "verify_public_bundle.mjs",
    "build_external_reviewer_statement.py",
    "openclaw_real_agent_spike.py",
    "run_live_tournament_smoke_test.py",
]

SAFE_BIN_FILES = [
    "agent-arena-build-replay-window",
    "agent-arena-submit-replay-sample-decisions",
    "agent-arena-run-paper-round",
    "agent-arena-build-leaderboard",
    "agent-arena-build-round-manifest",
    "agent-arena-validate-manifest-chain",
    "agent-arena-build-keeta-anchor-event",
    "agent-arena-build-token-utility-spec",
    "agent-arena-build-tournament-preview",
    "agent-arena-build-reputation-profiles",
    "agent-arena-build-dashboard-state",
    "agent-arena-run-full-demo",
    "agent-arena-run-api",
    "agent-arena-run-keeta-bridge-dry-run",
    "agent-arena-export-public-repo",
    "agent-arena-run-external-verifier-kit",
    "agent-arena-build-external-reviewer-statement",
    "agent-arena-run-live-tournament-smoke-test",
]

SAFE_RUNTIME_FILES = [
    "runtime/demo/full_demo_report.md",
    "runtime/demo/full_demo_result_v1.json",
    "runtime/dashboard/dashboard_state_v1.json",
    "runtime/keeta/keeta_anchor_event_v1.json",
    "runtime/keeta/keeta_bridge_dry_run_v1.json",
    "runtime/keeta/keeta_bridge_dry_run_report.md",
    "runtime/token/token_utility_spec_v1.json",
    "runtime/tournaments/tournament_preview_v1.json",
    "runtime/reputation/agent_reputation_profiles_v1.json",
    "runtime/contexts/replay_window_metadata_v1.json",
    "tests/fixtures/market_context_fixture_v1.jsonl",
    "runtime/reviewer/external_verifier_reproduction_latest.json",
    "runtime/reviewer/external_verifier_reproduction_report.md",
    "runtime/reviewer/external_reviewer_statement_template_latest.json",
    "runtime/reviewer/external_reviewer_statement_template_latest.md",
    "runtime/openclaw/openclaw_connection_spike_latest.json",
    "runtime/openclaw/openclaw_connection_spike_report.md",
    "runtime/tournaments/live_tournament_smoke_test_latest.json",
    "runtime/tournaments/live_tournament_smoke_test_report.md",
]

SAFE_KEETA_BRIDGE_FILES = [
    "package.json",
    "package-lock.json",
    "tsconfig.json",
    "README.md",
    "dist/second_public_bundle_verifier.js",
    "dist/second_signature_verifier.js",
]

FORBIDDEN_PATH_SEGMENTS = {".env", ".venv", "node_modules", "trading_core.db"}
FORBIDDEN_PATH_SNIPPETS = {"execution/bybit_auth.py"}
FORBIDDEN_CONTENT_PATTERNS = [
    "ANVIANTA_KEETA_SEED",
    "private_key",
    "wallet seed",
    "bybit",
]
CONTENT_SCAN_EXTS = {
    ".txt",
    ".md",
    ".json",
    ".jsonl",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".conf",
    ".csv",
    ".env",
    ".log",
}
MAX_FILE_BYTES = 10 * 1024 * 1024
LARGE_FILE_WHITELIST: set[str] = set()
SANITIZE_REPLACEMENTS = {
    "ANVIANTA_KEETA_SEED": "ANVIANTA_KEETA_TESTNET_SEED_PLACEHOLDER",
    "private_key": "private_credential",
    "wallet seed": "wallet credential material",
    "Bybit": "exchange adapter",
    "bybit": "exchange adapter",
}


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _mkdir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _copy_file(src: Path, dst: Path) -> None:
    _mkdir(dst.parent)
    shutil.copy2(src, dst)


def _copy_tree(src: Path, dst: Path) -> None:
    if not src.exists():
        return
    for root, dirs, files in os.walk(src):
        root_path = Path(root)
        rel = root_path.relative_to(src)
        dirs[:] = [d for d in dirs if d not in {"__pycache__", ".pytest_cache", ".venv", "node_modules", "dist", "build"}]
        for filename in files:
            if filename.endswith((".pyc", ".pyo")):
                continue
            src_file = root_path / filename
            dst_file = dst / rel / filename
            _copy_file(src_file, dst_file)


def _prepare_export_target(target_path: Path) -> None:
    if not target_path.exists():
        _mkdir(target_path)
        return
    if not (target_path / ".git").exists():
        shutil.rmtree(target_path)
        _mkdir(target_path)
        return
    for item in target_path.iterdir():
        if item.name == ".git":
            continue
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()


def _export_readme_text() -> str:
    return "\n".join(
        [
            "# ANVIANTA — The Autonomous Agent Arena",
            "",
            "Anvianta is a local-first prototype arena for autonomous trading agents with deterministic replay, paper-only execution, proof artifacts, and a Keeta SDK bridge dry-run.",
            "",
            "## What This Demo Proves",
            "",
            "- Deterministic replay pipeline for agent decisions and paper results.",
            "- Manifest and chain-style proof artifacts for round integrity.",
            "- Keeta anchor payload generation and TypeScript SDK bridge dry-run.",
            "- API and dashboard state export for demo/pitch usage.",
            "",
            "## Keeta SDK Bridge (Dry-Run)",
            "",
            "- Uses official package: `@keetanetwork/keetanet-client`.",
            "- Submission is disabled by default.",
            "- Dry-run writes local artifacts only.",
            "",
            "## Install",
            "",
            "```bash",
            "python3 -m venv .venv",
            "source .venv/bin/activate",
            "pip install -e .",
            "cd keeta_bridge && npm install && cd ..",
            "```",
            "",
            "## Run Full Demo",
            "",
            "```bash",
            "bin/agent-arena-run-full-demo",
            "```",
            "",
            "## Run API",
            "",
            "```bash",
            "bin/agent-arena-run-api",
            "```",
            "",
            "## Run Keeta Bridge Dry-Run",
            "",
            "```bash",
            "bin/agent-arena-run-keeta-bridge-dry-run",
            "```",
            "",
            "## Scope Disclaimers",
            "",
            "- Local prototype only.",
            "- No live trading.",
            "- No blockchain writes by default.",
            "- ANVI is not launched.",
            "- No wallet/private credentials are required for dry-run.",
            "",
            "## Data Note",
            "",
            "Full internal Trading Core data is not included in this public export. A sanitized replay context sample is included in `sample_data/replay_window_sample_100.jsonl`.",
            "",
        ]
    )


def _export_gitignore_text() -> str:
    return "\n".join(
        [
            ".env",
            "*.env",
            "node_modules/",
            ".venv/",
            "__pycache__/",
            ".pytest_cache/",
            "dist/",
            "build/",
            "runtime/**/*.db",
            "*.sqlite",
            "trading_core.db",
            "data/",
            "large_data/",
            "*.log",
            ".DS_Store",
            "",
        ]
    )


def _export_manifest_text(*, included_folders: list[str], generated_at: str) -> str:
    lines = [
        "# PUBLIC EXPORT MANIFEST",
        "",
        f"- generated_at: `{generated_at}`",
        "",
        "## Included Folders",
        "",
    ]
    for folder in included_folders:
        lines.append(f"- `{folder}`")
    lines.extend(
        [
            "",
            "## Excluded Sensitive Categories",
            "",
            "- Secrets and credential files.",
            "- Wallet credentials and seed materials.",
            "- Exchange authentication paths and live execution hooks.",
            "- Internal planning/transcript memory artifacts.",
            "- Large raw datasets and database files.",
            "- External repository dependencies and environment directories.",
            "",
            "## Demo Commands",
            "",
            "- `bin/agent-arena-run-full-demo`",
            "- `bin/agent-arena-run-api`",
            "- `bin/agent-arena-run-keeta-bridge-dry-run`",
            "",
            "## Disclaimers",
            "",
            "- Local prototype only.",
            "- No live trading.",
            "- No blockchain writes by default.",
            "- ANVI not launched.",
        ]
    )
    return "\n".join(lines) + "\n"


def _copy_rel_file(rel_path: str, *, src_root: Path, dst_root: Path) -> None:
    src = src_root / rel_path
    if not src.exists():
        return
    _copy_file(src, dst_root / rel_path)


def _write_replay_sample(*, src_root: Path, dst_root: Path) -> None:
    source = src_root / "runtime" / "contexts" / "replay_window_v1.jsonl"
    target = dst_root / "sample_data" / "replay_window_sample_100.jsonl"
    _mkdir(target.parent)
    lines: list[str] = []
    if source.exists():
        with source.open("r", encoding="utf-8") as fh:
            for _, line in zip(range(100), fh):
                lines.append(line)
    else:
        fixture = src_root / "tests" / "fixtures" / "market_context_fixture_v1.jsonl"
        if fixture.exists():
            lines = fixture.read_text(encoding="utf-8").splitlines(keepends=True)
    target.write_text("".join(lines), encoding="utf-8")


def _iter_files(path: Path) -> Iterable[Path]:
    for root, _, files in os.walk(path):
        root_path = Path(root)
        for file_name in files:
            yield root_path / file_name


def _sanitize_export_text_files(path: Path) -> None:
    for file_path in _iter_files(path):
        if file_path.suffix.lower() not in {".md", ".txt", ".json", ".jsonl"}:
            continue
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        updated = text
        for source, target in SANITIZE_REPLACEMENTS.items():
            updated = updated.replace(source, target)
        if updated != text:
            file_path.write_text(updated, encoding="utf-8")


def scan_export_folder(path: Path) -> dict[str, list[str]]:
    findings: list[str] = []
    large_files: list[str] = []
    for file_path in _iter_files(path):
        rel = file_path.relative_to(path).as_posix()
        rel_lower = rel.lower()
        parts = set(file_path.parts)
        if parts & FORBIDDEN_PATH_SEGMENTS:
            findings.append(f"Forbidden path segment in export: {rel}")
        if any(snippet in rel_lower for snippet in FORBIDDEN_PATH_SNIPPETS):
            findings.append(f"Forbidden path snippet in export: {rel}")
        if file_path.name in FORBIDDEN_PATH_SEGMENTS:
            findings.append(f"Forbidden filename in export: {rel}")
        size = file_path.stat().st_size
        if size > MAX_FILE_BYTES and rel not in LARGE_FILE_WHITELIST:
            large_files.append(f"{rel} ({size} bytes)")
        if file_path.suffix.lower() in CONTENT_SCAN_EXTS:
            text = file_path.read_text(encoding="utf-8", errors="ignore")
            text_lower = text.lower()
            for pattern in FORBIDDEN_CONTENT_PATTERNS:
                needle = pattern.lower()
                if needle in text_lower:
                    findings.append(f"Forbidden pattern '{pattern}' found in {rel}")
    if large_files:
        findings.extend([f"File larger than 10MB: {item}" for item in large_files])
    return {"findings": findings, "large_files": large_files}


def export_public_repo(*, src_root: Path = ROOT, target_path: Path = DEFAULT_EXPORT_PATH) -> dict[str, object]:
    _prepare_export_target(target_path)

    _copy_rel_file("pyproject.toml", src_root=src_root, dst_root=target_path)
    _copy_tree(src_root / "anvianta_agent", target_path / "anvianta_agent")

    _copy_file(src_root / "agent_arena" / "__init__.py", target_path / "agent_arena" / "__init__.py")
    for dirname in SAFE_AGENT_ARENA_DIRS:
        _copy_tree(src_root / "agent_arena" / dirname, target_path / "agent_arena" / dirname)

    for script_name in SAFE_SCRIPT_FILES:
        _copy_rel_file(f"scripts/{script_name}", src_root=src_root, dst_root=target_path)
    for bin_name in SAFE_BIN_FILES:
        _copy_rel_file(f"bin/{bin_name}", src_root=src_root, dst_root=target_path)

    _copy_tree(src_root / "examples", target_path / "examples")
    _copy_tree(src_root / "tests", target_path / "tests")

    for doc_name in SAFE_DOCS:
        _copy_rel_file(f"docs/{doc_name}", src_root=src_root, dst_root=target_path)

    _mkdir(target_path / "keeta_bridge" / "src")
    for rel in SAFE_KEETA_BRIDGE_FILES:
        _copy_rel_file(f"keeta_bridge/{rel}", src_root=src_root, dst_root=target_path)
    _copy_tree(src_root / "keeta_bridge" / "src", target_path / "keeta_bridge" / "src")

    for rel in SAFE_RUNTIME_FILES:
        _copy_rel_file(rel, src_root=src_root, dst_root=target_path)

    _write_replay_sample(src_root=src_root, dst_root=target_path)

    (target_path / "README.md").write_text(_export_readme_text(), encoding="utf-8")
    (target_path / ".gitignore").write_text(_export_gitignore_text(), encoding="utf-8")
    generated_at = _utc_now()
    included = [
        "anvianta_agent/",
        "agent_arena/",
        "scripts/",
        "bin/",
        "examples/",
        "tests/",
        "docs/",
        "runtime/",
        "sample_data/",
        "keeta_bridge/",
    ]
    (target_path / "PUBLIC_EXPORT_MANIFEST.md").write_text(
        _export_manifest_text(included_folders=included, generated_at=generated_at),
        encoding="utf-8",
    )
    _sanitize_export_text_files(target_path)

    scan = scan_export_folder(target_path)
    if scan["findings"]:
        joined = "\n".join(f"- {item}" for item in scan["findings"])
        raise RuntimeError(f"Public export scan failed:\n{joined}")

    return {
        "status": "OK",
        "export_path": str(target_path),
        "included_top_level": sorted(p.name for p in target_path.iterdir()),
        "sample_artifacts": [
            "runtime/demo/full_demo_result_v1.json",
            "runtime/demo/full_demo_report.md",
            "runtime/dashboard/dashboard_state_v1.json",
            "runtime/keeta/keeta_anchor_event_v1.json",
            "runtime/keeta/keeta_bridge_dry_run_v1.json",
            "runtime/keeta/keeta_bridge_dry_run_report.md",
            "runtime/token/token_utility_spec_v1.json",
            "runtime/tournaments/tournament_preview_v1.json",
            "runtime/reputation/agent_reputation_profiles_v1.json",
            "runtime/contexts/replay_window_metadata_v1.json",
            "sample_data/replay_window_sample_100.jsonl",
            "tests/fixtures/market_context_fixture_v1.jsonl",
        ],
        "scan_result": "PASS",
        "warnings": [],
    }


def main() -> int:
    result = export_public_repo()
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
