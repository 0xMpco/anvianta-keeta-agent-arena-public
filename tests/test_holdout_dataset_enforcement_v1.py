from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from agent_arena.contracts.holdout_dataset import DatasetSplitType, HoldoutWindowV1
from agent_arena.kernel.holdout_enforcement import (
    build_holdout_manifest,
    check_holdout_eligibility,
    compute_manifest_hash,
    mark_outcome_released,
    validate_no_overlap,
)


def _window(*, split_id: str, split_type: DatasetSplitType, start_min: int, end_min: int, status: str = "RELEASED") -> HoldoutWindowV1:
    base = datetime(2026, 5, 14, 10, 0, tzinfo=UTC)
    return HoldoutWindowV1(
        split_id=split_id,
        split_type=split_type,
        market_id="btc_5m_demo",
        timeframe="5m",
        start_ts=base + timedelta(minutes=start_min),
        end_ts=base + timedelta(minutes=end_min),
        outcome_release_status=status,
        outcome_release_at=(base + timedelta(minutes=end_min + 5)) if status == "RELEASED" else None,
        source_hash="sha256:" + "a" * 64,
    )


def test_no_overlap_manifest_passes_and_hash_is_deterministic() -> None:
    windows = [
        _window(split_id="train_1", split_type=DatasetSplitType.TRAINING, start_min=0, end_min=5),
        _window(split_id="hold_1", split_type=DatasetSplitType.HOLDOUT, start_min=5, end_min=10),
    ]
    manifest_a = build_holdout_manifest(manifest_id="m01", windows=windows, generated_at=datetime(2026, 5, 14, 12, 0, tzinfo=UTC))
    manifest_b = build_holdout_manifest(manifest_id="m01", windows=windows, generated_at=datetime(2026, 5, 14, 12, 0, tzinfo=UTC))
    assert manifest_a.manifest_hash == manifest_b.manifest_hash
    assert compute_manifest_hash(manifest_a) == manifest_a.manifest_hash


def test_overlapping_split_fails() -> None:
    windows = [
        _window(split_id="train_1", split_type=DatasetSplitType.TRAINING, start_min=0, end_min=6),
        _window(split_id="hold_1", split_type=DatasetSplitType.HOLDOUT, start_min=5, end_min=10),
    ]
    with pytest.raises(ValueError):
        validate_no_overlap(windows)


def test_public_replay_only_not_verified_eligible() -> None:
    row = _window(split_id="replay_1", split_type=DatasetSplitType.PUBLIC_REPLAY, start_min=0, end_min=5)
    result = check_holdout_eligibility(
        agent_id="agent_x",
        evaluated_windows=[row],
        decision_cutoff_ts=row.start_ts,
        reveal_deadline_ts=row.end_ts,
    )
    assert result.eligible_for_verified is False


def test_holdout_eligible_after_rules_satisfied() -> None:
    holdout = _window(split_id="hold_1", split_type=DatasetSplitType.HOLDOUT, start_min=0, end_min=5)
    result = check_holdout_eligibility(
        agent_id="agent_x",
        evaluated_windows=[holdout],
        decision_cutoff_ts=holdout.start_ts,
        reveal_deadline_ts=holdout.end_ts,
    )
    assert result.eligible_for_verified is True


def test_delayed_outcome_not_eligible_before_release() -> None:
    delayed = _window(split_id="delayed_1", split_type=DatasetSplitType.DELAYED_OUTCOME, start_min=0, end_min=5, status="LOCKED")
    result = check_holdout_eligibility(
        agent_id="agent_x",
        evaluated_windows=[delayed],
        decision_cutoff_ts=delayed.start_ts,
        reveal_deadline_ts=delayed.end_ts,
    )
    assert result.eligible_for_verified is False
    released = mark_outcome_released(delayed, released_at=delayed.end_ts + timedelta(minutes=3))
    result_released = check_holdout_eligibility(
        agent_id="agent_x",
        evaluated_windows=[released],
        decision_cutoff_ts=released.start_ts,
        reveal_deadline_ts=released.end_ts,
    )
    assert result_released.eligible_for_verified is True
