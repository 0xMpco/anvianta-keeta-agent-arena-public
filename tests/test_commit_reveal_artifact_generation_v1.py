from __future__ import annotations

import json
from pathlib import Path

from scripts.build_commit_reveal_artifacts import run


def test_commit_reveal_generator_emits_artifacts(tmp_path: Path) -> None:
    src = tmp_path / "runtime" / "decisions"
    src.mkdir(parents=True)
    row = {
        "record_version": "agent_arena.decision_record.v1",
        "decision": {
            "schema_version": "agent_arena.agent_decision.v1",
            "agent_id": "sample_agent_no_trade",
            "context_id": "ctx_test_1",
            "action": "NO_TRADE",
            "confidence": 0.8,
            "target_exposure": 0.0,
            "reasoning": "demo",
            "feature_refs_used": [],
            "created_at": "2026-01-01T00:00:00Z",
            "sdk_version": "0.2.0",
            "signing_algorithm": "LEGACY_UNSIGNED_DEMO_ONLY",
        },
    }
    (src / "decisions_v1.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")

    out = tmp_path / "runtime" / "commit_reveal"
    result = run(decision_paths=[src / "decisions_v1.jsonl"], output_dir=out, round_id="round_test")
    assert result["commitments"] == 1
    assert (out / "commitments_v1.jsonl").exists()
    assert (out / "reveals_v1.jsonl").exists()
    assert any((out / "audit").glob("*.json"))
