from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.dashboard.agent_performance_timeline import (
    build_agent_performance_timeline,
    build_agent_performance_timeline_manifest,
    export_agent_performance_timeline,
)
from scripts.run_decision_intake_ledger_demo import run_decision_intake_ledger_demo
from scripts.run_demo_account_execution_ledger_demo import run_demo_account_execution_ledger_demo
from scripts.run_agent_performance_timeline_demo import run_agent_performance_timeline_demo


def _build_source_ledgers(tmp_path: Path) -> tuple[Path, Path]:
    intake_ledger = tmp_path / "decision_intake_ledger.jsonl"
    intake_manifest = tmp_path / "decision_intake_manifest.json"
    exec_ledger = tmp_path / "execution_ledger.jsonl"
    exec_manifest = tmp_path / "execution_manifest.json"
    run_decision_intake_ledger_demo(ledger_path=intake_ledger, manifest_path=intake_manifest)
    run_demo_account_execution_ledger_demo(ledger_path=exec_ledger, manifest_path=exec_manifest)
    return intake_ledger, exec_ledger


def test_timeline_includes_decision_only_entry(tmp_path: Path) -> None:
    intake, exec_ledger = _build_source_ledgers(tmp_path)
    timeline = build_agent_performance_timeline(
        decision_intake_ledger_path=intake,
        demo_account_execution_ledger_path=exec_ledger,
        generated_at=datetime(2026, 5, 8, 22, 1, 0, tzinfo=UTC),
    )
    assert any(row.event_type == "DECISION_ONLY" for row in timeline.entries)


def test_timeline_includes_executed_entry_when_matching_execution_exists(tmp_path: Path) -> None:
    intake, exec_ledger = _build_source_ledgers(tmp_path)
    intake_lines = [line for line in intake.read_text(encoding="utf-8").splitlines() if line.strip()]
    intake_first = json.loads(intake_lines[0])
    exec_lines = [line for line in exec_ledger.read_text(encoding="utf-8").splitlines() if line.strip()]
    exec_first = json.loads(exec_lines[0])
    exec_first["agent_id"] = intake_first["agent_id"]
    exec_first["enrollment_id"] = intake_first["enrollment_id"]
    exec_first["decision_id"] = intake_first["decision_id"]
    exec_first["execution_status"] = "EXECUTED_LOCAL_SIMULATION"
    exec_lines[0] = json.dumps(exec_first, sort_keys=True, ensure_ascii=True)
    exec_ledger.write_text("\n".join(exec_lines) + "\n", encoding="utf-8")
    timeline = build_agent_performance_timeline(decision_intake_ledger_path=intake, demo_account_execution_ledger_path=exec_ledger)
    assert any(row.event_type == "EXECUTED" for row in timeline.entries)


def test_rejected_intake_appears_correctly(tmp_path: Path) -> None:
    intake, exec_ledger = _build_source_ledgers(tmp_path)
    timeline = build_agent_performance_timeline(decision_intake_ledger_path=intake, demo_account_execution_ledger_path=exec_ledger)
    assert any(row.decision_status == "REJECTED" for row in timeline.entries)


def test_unmatched_execution_appears_as_warning(tmp_path: Path) -> None:
    intake, exec_ledger = _build_source_ledgers(tmp_path)
    # inject unmatched execution by mutating first execution row key
    lines = [line for line in exec_ledger.read_text(encoding="utf-8").splitlines() if line.strip()]
    first = json.loads(lines[0])
    first["decision_id"] = "unmatched_decision_id_999"
    lines[0] = json.dumps(first, sort_keys=True, ensure_ascii=True)
    exec_ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")
    timeline = build_agent_performance_timeline(decision_intake_ledger_path=intake, demo_account_execution_ledger_path=exec_ledger)
    assert any(row.event_type == "UNMATCHED_EXECUTION" for row in timeline.entries)
    assert len(timeline.warnings) >= 1


def test_deterministic_ordering(tmp_path: Path) -> None:
    intake, exec_ledger = _build_source_ledgers(tmp_path)
    a = build_agent_performance_timeline(
        decision_intake_ledger_path=intake,
        demo_account_execution_ledger_path=exec_ledger,
        generated_at=datetime(2026, 5, 8, 22, 2, 0, tzinfo=UTC),
    )
    b = build_agent_performance_timeline(
        decision_intake_ledger_path=intake,
        demo_account_execution_ledger_path=exec_ledger,
        generated_at=datetime(2026, 5, 8, 22, 2, 0, tzinfo=UTC),
    )
    assert [row.timeline_entry_id for row in a.entries] == [row.timeline_entry_id for row in b.entries]


def test_deterministic_manifest_hash(tmp_path: Path) -> None:
    intake, exec_ledger = _build_source_ledgers(tmp_path)
    timeline = build_agent_performance_timeline(
        decision_intake_ledger_path=intake,
        demo_account_execution_ledger_path=exec_ledger,
        generated_at=datetime(2026, 5, 8, 22, 3, 0, tzinfo=UTC),
    )
    a = build_agent_performance_timeline_manifest(
        timeline=timeline,
        timeline_path=tmp_path / "timeline.json",
        generated_at=datetime(2026, 5, 8, 22, 3, 0, tzinfo=UTC),
    )
    b = build_agent_performance_timeline_manifest(
        timeline=timeline,
        timeline_path=tmp_path / "timeline.json",
        generated_at=datetime(2026, 5, 8, 22, 3, 0, tzinfo=UTC),
    )
    assert a.manifest_hash == b.manifest_hash


def test_demo_artifact_deterministic(tmp_path: Path) -> None:
    timeline_path = tmp_path / "timeline_demo.json"
    manifest_path = tmp_path / "timeline_manifest_demo.json"
    first = run_agent_performance_timeline_demo(timeline_path=timeline_path, manifest_path=manifest_path)
    second = run_agent_performance_timeline_demo(timeline_path=timeline_path, manifest_path=manifest_path)
    assert first == second


def test_export_agent_performance_timeline_writes_files(tmp_path: Path) -> None:
    intake, exec_ledger = _build_source_ledgers(tmp_path)
    timeline_path = tmp_path / "timeline.json"
    manifest_path = tmp_path / "timeline_manifest.json"
    result = export_agent_performance_timeline(
        decision_intake_ledger_path=intake,
        demo_account_execution_ledger_path=exec_ledger,
        timeline_path=timeline_path,
        manifest_path=manifest_path,
        generated_at=datetime(2026, 5, 8, 22, 4, 0, tzinfo=UTC),
    )
    assert timeline_path.exists()
    assert manifest_path.exists()
    assert result.timeline.timeline_hash is not None
