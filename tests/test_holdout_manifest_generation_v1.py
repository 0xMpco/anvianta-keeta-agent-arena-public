from __future__ import annotations

import json
from pathlib import Path

from scripts.build_holdout_manifest import run


def test_holdout_manifest_generator_writes_expected_files(tmp_path: Path) -> None:
    replay = tmp_path / "runtime" / "contexts" / "replay_window_v1.jsonl"
    replay.parent.mkdir(parents=True)
    replay.write_text(json.dumps({"context_id": "ctx1", "symbol": "BTCUSDT", "timeframe": "15m", "base_ts": "2026-01-01T00:00:00Z"}) + "\n", encoding="utf-8")
    out = tmp_path / "runtime" / "holdout" / "holdout_manifest_v1.json"
    latest = tmp_path / "runtime" / "holdout" / "holdout_manifest_latest.json"
    result = run(replay_contexts_path=replay, output_path=out, latest_output_path=latest)
    assert result["status"] == "OK"
    assert out.exists() and latest.exists()
