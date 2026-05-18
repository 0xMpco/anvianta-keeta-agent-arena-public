from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime

from agent_arena.contracts.holdout_dataset import (
    DatasetSplitType,
    HoldoutDatasetManifestV1,
    HoldoutEvaluationEligibilityV1,
    HoldoutWindowV1,
)


def _canonical_hash(payload: dict[str, object]) -> str:
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return f"sha256:{hashlib.sha256(text.encode('utf-8')).hexdigest()}"


def compute_manifest_hash(manifest: HoldoutDatasetManifestV1) -> str:
    payload = manifest.model_dump(mode="json")
    payload.pop("manifest_hash", None)
    payload.pop("generated_at", None)
    return _canonical_hash(payload)


def validate_no_overlap(windows: list[HoldoutWindowV1]) -> None:
    by_market_tf: dict[tuple[str, str], list[HoldoutWindowV1]] = {}
    for row in windows:
        by_market_tf.setdefault((row.market_id, row.timeframe), []).append(row)
    for _, rows in by_market_tf.items():
        rows = sorted(rows, key=lambda r: r.start_ts)
        for i in range(1, len(rows)):
            prev = rows[i - 1]
            cur = rows[i]
            if cur.start_ts < prev.end_ts:
                raise ValueError(f"overlapping holdout/training windows: {prev.split_id} and {cur.split_id}")


def build_holdout_manifest(*, manifest_id: str, windows: list[HoldoutWindowV1], generated_at: datetime | None = None) -> HoldoutDatasetManifestV1:
    validate_no_overlap(windows)
    manifest = HoldoutDatasetManifestV1(
        manifest_id=manifest_id,
        generated_at=(generated_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0),
        windows=sorted(windows, key=lambda r: (r.market_id, r.timeframe, r.start_ts, r.split_id)),
        manifest_hash="sha256:" + "0" * 64,
        limitations=[
            "Operator-curated split metadata remains trusted input.",
            "No network or chain anchoring in holdout v1.",
        ],
    )
    return manifest.model_copy(update={"manifest_hash": compute_manifest_hash(manifest)})


def reject_public_replay_as_verified_evaluation(*, split_types: list[DatasetSplitType]) -> tuple[bool, str | None]:
    if split_types and all(t == DatasetSplitType.PUBLIC_REPLAY for t in split_types):
        return False, "public replay-only evaluation is experimental and not verified-eligible"
    return True, None


def mark_outcome_released(window: HoldoutWindowV1, *, released_at: datetime | None = None) -> HoldoutWindowV1:
    return window.model_copy(
        update={
            "outcome_release_status": "RELEASED",
            "outcome_release_at": (released_at or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0),
        }
    )


def check_holdout_eligibility(
    *,
    agent_id: str,
    evaluated_windows: list[HoldoutWindowV1],
    decision_cutoff_ts: datetime,
    reveal_deadline_ts: datetime,
    now: datetime | None = None,
) -> HoldoutEvaluationEligibilityV1:
    reasons: list[str] = []
    split_types = [w.split_type for w in evaluated_windows]
    replay_ok, replay_reason = reject_public_replay_as_verified_evaluation(split_types=split_types)
    if not replay_ok and replay_reason:
        reasons.append(replay_reason)

    has_verified_grade_window = any(w.split_type in {DatasetSplitType.HOLDOUT, DatasetSplitType.DELAYED_OUTCOME} for w in evaluated_windows)
    if not has_verified_grade_window:
        reasons.append("no holdout or delayed-outcome window in evaluated set")

    for w in evaluated_windows:
        if w.outcome_release_at is not None and w.outcome_release_at < reveal_deadline_ts:
            reasons.append(f"outcome released before reveal deadline for split_id={w.split_id}")
        if w.split_type == DatasetSplitType.DELAYED_OUTCOME and w.outcome_release_status != "RELEASED":
            reasons.append(f"delayed outcome not released for split_id={w.split_id}")

    if decision_cutoff_ts > reveal_deadline_ts:
        reasons.append("decision cutoff is after reveal deadline")

    ok = len(reasons) == 0
    return HoldoutEvaluationEligibilityV1(
        agent_id=agent_id,
        eligible_for_verified=ok,
        status="VERIFIED_ELIGIBLE" if ok else "EXPERIMENTAL_ONLY",
        reasons=reasons,
        checked_windows=len(evaluated_windows),
        checked_at=(now or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0),
    )

