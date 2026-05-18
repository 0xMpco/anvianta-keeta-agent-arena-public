from __future__ import annotations

import json
from pathlib import Path

from scripts.run_arena_lobby_demo import run_arena_lobby_demo


ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "artifacts" / "arena_lobby" / "arena_lobby_state.json"


def _lobby() -> dict:
    return run_arena_lobby_demo()["lobby_state"]


def test_lobby_contains_signal_arena_v1_card() -> None:
    lobby = _lobby()
    arena_types = [card["arena_type"] for card in lobby["arena_cards"]]
    assert "SIGNAL_ARENA_V1" in arena_types


def test_lobby_contains_demo_account_arena_v2_card() -> None:
    lobby = _lobby()
    arena_types = [card["arena_type"] for card in lobby["arena_cards"]]
    assert "DEMO_ACCOUNT_ARENA_V2" in arena_types


def test_runtime_summaries_include_openclaw_and_hermes() -> None:
    lobby = _lobby()
    runtimes = [row["runtime_type"] for row in lobby["runtime_summaries"]]
    assert "OPENCLAW" in runtimes
    assert "HERMES" in runtimes


def test_eligible_agent_counts_are_deterministic() -> None:
    lobby = _lobby()
    by_arena = {row["arena_type"]: row for row in lobby["arena_cards"]}
    assert by_arena["SIGNAL_ARENA_V1"]["eligible_agent_count"] == 2
    assert by_arena["DEMO_ACCOUNT_ARENA_V2"]["eligible_agent_count"] == 4


def test_active_enrollment_counts_are_deterministic() -> None:
    lobby = _lobby()
    by_arena = {row["arena_type"]: row for row in lobby["arena_cards"]}
    assert by_arena["SIGNAL_ARENA_V1"]["active_enrollment_count"] == 2
    assert by_arena["DEMO_ACCOUNT_ARENA_V2"]["active_enrollment_count"] == 2


def test_exported_artifact_is_deterministic() -> None:
    first = run_arena_lobby_demo()
    second = run_arena_lobby_demo()
    assert first == second
    assert OUT_PATH.exists()
    payload = json.loads(OUT_PATH.read_text(encoding="utf-8"))
    assert payload["lobby_state"]["schema_version"] == "agent_arena.arena_lobby_state.v1"
