from __future__ import annotations

import subprocess
from pathlib import Path

from scripts.check_clean_public_clone_reviewer_commands import CommandSpec, _ensure_documented_commands_exist, _evaluate


def _done(returncode: int, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=["x"], returncode=returncode, stdout=stdout, stderr=stderr)


def test_missing_documented_command_is_fail(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "keeta_bridge").mkdir(parents=True)
    # intentionally missing files
    missing = _ensure_documented_commands_exist(repo)
    assert missing


def test_module_not_found_is_fail() -> None:
    spec = CommandSpec(name="python_verifier", command=["python"], expected_statuses={"PASS"})
    result = _done(1, stdout='{"status":"PASS"}\n', stderr="Traceback\nModuleNotFoundError: No module named 'agent_arena.verifier'\n")
    evaluated = _evaluate(spec, result)
    assert evaluated["module_not_found"] is True
    assert evaluated["ok"] is False


def test_signature_warn_is_accepted() -> None:
    spec = CommandSpec(
        name="signature_verifier",
        command=["python"],
        expected_statuses={"PASS", "WARN", "NOT_APPLICABLE"},
        allow_warn=True,
    )
    result = _done(1, stdout='{"status":"WARN","unsigned_legacy_demo_count":408}\n', stderr="")
    evaluated = _evaluate(spec, result)
    assert evaluated["status"] == "WARN"
    assert evaluated["ok"] is True
