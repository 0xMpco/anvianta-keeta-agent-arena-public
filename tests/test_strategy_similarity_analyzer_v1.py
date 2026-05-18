from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

from agent_arena.research.strategy_similarity import build_strategy_similarity_report


def _row(agent_id: str, decision_id: str, context_id: str, action: str, ts: datetime) -> dict[str, object]:
    return {
        "schema_version": "agent_arena.decision_intake_ledger_entry.v1",
        "ledger_entry_id": f"entry_{agent_id}_{decision_id}",
        "sequence_number": 1,
        "created_at": ts.isoformat().replace("+00:00", "Z"),
        "agent_id": agent_id,
        "enrollment_id": "enr_x",
        "arena_type": "SIGNAL_ARENA_V1",
        "decision_id": decision_id,
        "submission_status": "ACCEPTED",
        "submission_record_hash": "sha256:" + (agent_id + decision_id).encode("utf-8").hex()[:64].ljust(64, "0"),
        "previous_entry_hash": None,
        "entry_hash": "sha256:" + "a" * 64,
        "source": "api",
        "metadata": {
            "decision_payload": {
                "context_id": context_id,
                "action": action,
                "created_at": ts.isoformat().replace("+00:00", "Z"),
            }
        },
    }


def test_identical_streams_produce_high_signal() -> None:
    t0 = datetime(2026, 5, 14, 11, 0, 0, tzinfo=UTC)
    rows: list[dict[str, object]] = []
    for idx in range(5):
        ts = t0 + timedelta(minutes=idx)
        rows.append(_row("agent_a", f"da_{idx}", f"ctx_{idx}", "LONG", ts))
        rows.append(_row("agent_b", f"db_{idx}", f"ctx_{idx}", "LONG", ts))
    report = build_strategy_similarity_report(decision_rows=rows)
    assert report.pairs[0].suspicion_level == "HIGH"


def test_unrelated_streams_produce_low_signal() -> None:
    t0 = datetime(2026, 5, 14, 11, 0, 0, tzinfo=UTC)
    rows = [
        _row("agent_a", "a1", "ctx_1", "LONG", t0),
        _row("agent_a", "a2", "ctx_2", "SHORT", t0 + timedelta(minutes=3)),
        _row("agent_b", "b1", "ctx_9", "FLAT", t0 + timedelta(hours=1)),
    ]
    report = build_strategy_similarity_report(decision_rows=rows)
    assert report.pairs == []


def test_partial_overlap_produces_medium_or_low_expected() -> None:
    t0 = datetime(2026, 5, 14, 11, 0, 0, tzinfo=UTC)
    rows = [
        _row("agent_a", "a1", "ctx_1", "LONG", t0),
        _row("agent_a", "a2", "ctx_2", "LONG", t0 + timedelta(minutes=1)),
        _row("agent_a", "a3", "ctx_3", "SHORT", t0 + timedelta(minutes=2)),
        _row("agent_b", "b1", "ctx_1", "LONG", t0),
        _row("agent_b", "b2", "ctx_2", "SHORT", t0 + timedelta(minutes=1)),
        _row("agent_b", "b3", "ctx_9", "FLAT", t0 + timedelta(minutes=2)),
    ]
    report = build_strategy_similarity_report(decision_rows=rows)
    assert report.pairs[0].suspicion_level in {"LOW", "MEDIUM"}


def test_no_decisions_handled_safely() -> None:
    report = build_strategy_similarity_report(decision_rows=[])
    assert report.analyzed_decisions_count == 0
    assert report.analyzed_agents_count == 0
    assert report.pairs == []


def test_artifact_hash_deterministic() -> None:
    t0 = datetime(2026, 5, 14, 11, 0, 0, tzinfo=UTC)
    rows = [_row("agent_a", "a1", "ctx_1", "LONG", t0), _row("agent_b", "b1", "ctx_1", "LONG", t0)]
    a = build_strategy_similarity_report(decision_rows=rows, generated_at=datetime(2026, 5, 14, 11, 0, 0, tzinfo=UTC))
    b = build_strategy_similarity_report(decision_rows=rows, generated_at=datetime(2026, 5, 14, 11, 1, 0, tzinfo=UTC))
    assert a.artifact_hash == b.artifact_hash


def test_report_includes_limitations() -> None:
    report = build_strategy_similarity_report(decision_rows=[])
    assert len(report.limitations) > 0


def test_cli_produces_json_report(tmp_path: Path) -> None:
    ledger_path = tmp_path / "decision_intake_ledger.jsonl"
    rows = [
        _row("agent_a", "a1", "ctx_1", "LONG", datetime(2026, 5, 14, 11, 0, 0, tzinfo=UTC)),
        _row("agent_b", "b1", "ctx_1", "LONG", datetime(2026, 5, 14, 11, 0, 0, tzinfo=UTC)),
    ]
    ledger_path.write_text("\n".join(json.dumps(row, ensure_ascii=True, sort_keys=True) for row in rows) + "\n", encoding="utf-8")
    output_path = tmp_path / "report.json"

    root = Path(__file__).resolve().parents[1]
    cmd = [
        "python3",
        "-m",
        "scripts.build_strategy_similarity_report",
        "--decisions-path",
        str(ledger_path),
        "--output-path",
        str(output_path),
    ]
    completed = subprocess.run(cmd, cwd=root, check=True, capture_output=True, text=True)
    assert completed.returncode == 0
    report = json.loads(output_path.read_text(encoding="utf-8"))
    assert report["schema_version"] == "agent_arena.strategy_similarity_report.v1"
