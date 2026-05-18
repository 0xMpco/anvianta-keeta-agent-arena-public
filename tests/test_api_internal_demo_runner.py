from __future__ import annotations

from pathlib import Path

import pytest

from agent_arena.api.internal_demo_runner import (
    DEMO_ONLY_ALLOWED_MODULES,
    InternalDemoScriptRunnerError,
    run_internal_demo_script_only,
)


def test_allowlist_rejects_unknown_module(tmp_path: Path) -> None:
    with pytest.raises(InternalDemoScriptRunnerError, match="allowlisted"):
        run_internal_demo_script_only(repo_root=tmp_path, module="scripts.not_real")


def test_helper_has_timeout_parameter() -> None:
    result = run_internal_demo_script_only(
        repo_root=Path(__file__).resolve().parents[1],
        module="scripts.run_sdk_demo",
        timeout_seconds=1,
    )
    assert result.module == "scripts.run_sdk_demo"
    assert isinstance(result.ok, bool)


def test_helper_structured_failure_nonzero(tmp_path: Path) -> None:
    module = "scripts.build_replay_window"
    assert module in DEMO_ONLY_ALLOWED_MODULES
    result = run_internal_demo_script_only(
        repo_root=Path(__file__).resolve().parents[1],
        module=module,
        args=["--rows", "-1"],
    )
    assert result.ok is False
    assert result.returncode != 0
    assert result.error is not None
