from __future__ import annotations

from pathlib import Path

from scripts.build_leaderboard_split_artifact import run


def test_leaderboard_split_generator(tmp_path: Path) -> None:
    src = Path("artifacts/public_leaderboard/public_leaderboard.json")
    out = tmp_path / "leaderboard_split_latest.json"
    result = run(public_leaderboard_path=src, output_path=out)
    assert result["status"] == "OK"
    assert out.exists()
