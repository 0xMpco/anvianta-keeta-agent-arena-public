from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DEMO_ONLY_ALLOWED_MODULES: frozenset[str] = frozenset(
    {
        "scripts.run_paper_round",
        "scripts.build_leaderboard",
        "scripts.build_round_manifest",
        "scripts.run_sdk_demo",
        "scripts.run_full_demo",
        "scripts.validate_manifest_chain",
        "scripts.build_replay_window",
        "scripts.submit_replay_sample_decisions",
        "scripts.build_keeta_anchor_event",
        "scripts.build_token_utility_spec",
        "scripts.build_tournament_preview",
        "scripts.build_reputation_profiles",
    }
)


class InternalDemoScriptRunnerError(RuntimeError):
    pass


@dataclass(frozen=True)
class InternalDemoScriptResult:
    ok: bool
    module: str
    returncode: int
    parsed_json: dict[str, Any] | None
    stdout: str
    stderr: str
    error: str | None = None


def run_internal_demo_script_only(
    *,
    repo_root: Path,
    module: str,
    args: list[str] | None = None,
    timeout_seconds: int = 25,
) -> InternalDemoScriptResult:
    """Run a fixed allowlisted internal demo script.

    DEMO_ONLY: this helper must never execute user-provided module names.
    Only modules listed in `DEMO_ONLY_ALLOWED_MODULES` are accepted.
    """
    if module not in DEMO_ONLY_ALLOWED_MODULES:
        raise InternalDemoScriptRunnerError(f"module not allowlisted for demo runner: {module}")

    cmd = [sys.executable, "-m", module]
    if args:
        cmd.extend(args)

    try:
        done = subprocess.run(
            cmd,
            cwd=str(repo_root),
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        return InternalDemoScriptResult(
            ok=False,
            module=module,
            returncode=124,
            parsed_json=None,
            stdout=str(exc.stdout or ""),
            stderr=str(exc.stderr or ""),
            error=f"timeout after {timeout_seconds}s",
        )

    raw_stdout = done.stdout.strip()
    parsed: dict[str, Any] | None = None
    if raw_stdout:
        try:
            loaded = json.loads(raw_stdout)
            if isinstance(loaded, dict):
                parsed = loaded
            else:
                parsed = {"value": loaded}
        except json.JSONDecodeError:
            parsed = None

    return InternalDemoScriptResult(
        ok=(done.returncode == 0),
        module=module,
        returncode=done.returncode,
        parsed_json=parsed,
        stdout=raw_stdout,
        stderr=done.stderr.strip(),
        error=None if done.returncode == 0 else "script exited non-zero",
    )
