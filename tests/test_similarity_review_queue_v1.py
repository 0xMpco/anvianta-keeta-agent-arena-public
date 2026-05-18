from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.similarity_review import SimilarityReviewCaseV1
from agent_arena.research.similarity_review import (
    append_reviewer_decision,
    build_evidence_packet,
    build_review_cases_from_similarity_report,
    write_review_queue,
)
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


def test_high_similarity_pair_becomes_open_case() -> None:
    t0 = datetime(2026, 5, 14, 12, 0, 0, tzinfo=UTC)
    rows = []
    for i in range(5):
        ts = t0.replace(minute=t0.minute + i)
        rows.append(_row("agent_a", f"a{i}", f"ctx_{i}", "LONG", ts))
        rows.append(_row("agent_b", f"b{i}", f"ctx_{i}", "LONG", ts))
    report = build_strategy_similarity_report(decision_rows=rows)
    cases = build_review_cases_from_similarity_report(report=report)
    assert cases
    assert cases[0].status == "OPEN"


def test_low_similarity_pair_is_ignored() -> None:
    t0 = datetime(2026, 5, 14, 12, 0, 0, tzinfo=UTC)
    rows = [
        _row("agent_a", "a1", "ctx_1", "LONG", t0),
        _row("agent_b", "b1", "ctx_9", "SHORT", t0),
    ]
    report = build_strategy_similarity_report(decision_rows=rows)
    cases = build_review_cases_from_similarity_report(report=report)
    assert cases == []


def test_evidence_packet_deterministic_hash_with_fixed_inputs() -> None:
    pair_report = build_strategy_similarity_report(
        decision_rows=[
            _row("agent_a", "a1", "ctx_1", "LONG", datetime(2026, 5, 14, 12, 0, 0, tzinfo=UTC)),
            _row("agent_b", "b1", "ctx_1", "LONG", datetime(2026, 5, 14, 12, 0, 0, tzinfo=UTC)),
        ]
    )
    case = SimilarityReviewCaseV1(
        case_id="simcase_test",
        agent_a="agent_a",
        agent_b="agent_b",
        source_report_hash=pair_report.artifact_hash,
        suspicion_level="HIGH",
        reasons=["x"],
        evidence_refs=[],
        status="OPEN",
        created_at=datetime(2026, 5, 14, 12, 0, 0, tzinfo=UTC),
        case_hash="sha256:" + "0" * 64,
    )
    pair = pair_report.pairs[0]
    t = datetime(2026, 5, 14, 12, 0, 0, tzinfo=UTC)
    a = build_evidence_packet(case=case, pair=pair, sampled_matching_contexts=["ctx_1"], generated_at=t)
    b = build_evidence_packet(case=case, pair=pair, sampled_matching_contexts=["ctx_1"], generated_at=t)
    assert a.evidence_hash == b.evidence_hash


def test_reviewer_decision_hash_chain_works(tmp_path: Path) -> None:
    path = tmp_path / "similarity_review_decisions.jsonl"
    d1 = append_reviewer_decision(case_id="simcase_1", reviewer_id="rev_1", decision="MONITOR", rationale="watch", decisions_path=path)
    d2 = append_reviewer_decision(
        case_id="simcase_1",
        reviewer_id="rev_2",
        decision="ESCALATE_TO_GOVERNANCE",
        rationale="strong signal",
        decisions_path=path,
    )
    assert d2.previous_decision_hash == d1.decision_hash


def test_no_auto_disqualification_happens(tmp_path: Path) -> None:
    out = tmp_path / "queue.json"
    p = SimilarityReviewCaseV1(
        case_id="simcase_2",
        agent_a="agent_a",
        agent_b="agent_b",
        source_report_hash="sha256:" + "1" * 64,
        suspicion_level="HIGH",
        reasons=["match"],
        evidence_refs=[],
        status="OPEN",
        created_at=datetime(2026, 5, 14, 12, 0, 0, tzinfo=UTC),
        case_hash="sha256:" + "2" * 64,
    )
    write_review_queue(cases=[p], output_path=out)
    body = json.loads(out.read_text(encoding="utf-8"))
    assert "No automatic disqualification" in " ".join(body["limitations"])


def test_cli_produces_queue_output(tmp_path: Path) -> None:
    report_path = tmp_path / "report.json"
    output_path = tmp_path / "queue.json"
    evidence_dir = tmp_path / "evidence"
    rows = []
    t0 = datetime(2026, 5, 14, 12, 0, 0, tzinfo=UTC)
    for i in range(4):
        ts = t0.replace(minute=t0.minute + i)
        rows.append(_row("agent_a", f"a{i}", f"ctx_{i}", "LONG", ts))
        rows.append(_row("agent_b", f"b{i}", f"ctx_{i}", "LONG", ts))
    report = build_strategy_similarity_report(decision_rows=rows)
    report_path.write_text(json.dumps(report.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")

    root = Path(__file__).resolve().parents[1]
    cmd = [
        "python3",
        "-m",
        "scripts.build_similarity_review_queue",
        "--report-path",
        str(report_path),
        "--output-path",
        str(output_path),
        "--evidence-dir",
        str(evidence_dir),
    ]
    completed = subprocess.run(cmd, cwd=root, check=True, capture_output=True, text=True)
    assert completed.returncode == 0
    queue = json.loads(output_path.read_text(encoding="utf-8"))
    assert queue["schema_version"] == "agent_arena.similarity_review_queue.v1"
