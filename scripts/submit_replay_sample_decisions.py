from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_arena.contracts.agent_decision import AgentDecisionV1
from agent_arena.contracts.market_context import MarketContextV1
from agent_arena.sdk.signing import decision_payload_hash
from agent_arena.storage.jsonl_store import read_jsonl


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPLAY_CONTEXTS = ROOT / "runtime" / "contexts" / "replay_window_v1.jsonl"
DEFAULT_OUT = ROOT / "runtime" / "decisions" / "replay_decisions_v1.jsonl"
DEFAULT_REPORT = ROOT / "runtime" / "decisions" / "replay_decision_report.md"


def _momentum_action(ctx: MarketContextV1) -> tuple[str, float]:
    stack = (ctx.trend_stack_15_60_240 or "").lower()
    htf15 = (ctx.htf_15_trend_direction or "").lower()
    trend = (ctx.canonical_trend_label or "").lower()
    if any(tok in stack for tok in ("down", "bear")) or "down" in htf15 or "bear" in trend:
        return "SHORT", -0.2
    return "LONG", 0.2


def _contrarian_action(ctx: MarketContextV1) -> tuple[str, float]:
    act, exp = _momentum_action(ctx)
    if act == "LONG":
        return "SHORT", -0.18
    return "LONG", 0.18


def _mk_decision(*, agent_id: str, ctx: MarketContextV1, action: str, exposure: float, confidence: float, reasoning: str, refs: list[str]) -> dict[str, Any]:
    d = AgentDecisionV1(
        agent_id=agent_id,
        context_id=ctx.context_id,
        action=action,  # type: ignore[arg-type]
        confidence=confidence,
        target_exposure=exposure,
        reasoning=reasoning,
        feature_refs_used=refs,
        created_at=ctx.base_ts,
        sdk_version="sdk-alpha-replay",
    )
    payload = d.model_dump(mode="json")
    payload["payload_hash"] = decision_payload_hash(payload)
    return {
        "record_version": "agent_arena.decision_record.v1",
        "ingested_at": ctx.base_ts.isoformat().replace("+00:00", "Z"),
        "decision": payload,
    }


def _report(*, out: Path, contexts_path: Path, rows: int, decisions: int) -> str:
    ts = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    return "\n".join(
        [
            "# Replay Decision Report",
            "",
            f"- Generated at: `{ts}`",
            f"- Replay contexts: `{contexts_path}`",
            f"- Context rows used: `{rows}`",
            f"- Decisions written: `{decisions}`",
            f"- Output: `{out}`",
            "",
            "- Demo-only replay decision agents. No profitability claims.",
            "- Local-only, paper-only Signal Arena v1.",
        ]
    ) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Create deterministic replay sample decisions for SDK demo agents.")
    parser.add_argument("--contexts", default=str(DEFAULT_REPLAY_CONTEXTS))
    parser.add_argument("--output", default=str(DEFAULT_OUT))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    parser.add_argument("--rows", type=int, default=20)
    args = parser.parse_args()

    rows = max(1, int(args.rows))
    contexts_rows = read_jsonl(Path(args.contexts))
    contexts = [MarketContextV1.model_validate(row) for row in contexts_rows[:rows]]
    if not contexts:
        raise ValueError("Replay window is empty. Build replay window first.")

    records: list[dict[str, Any]] = []
    for ctx in contexts:
        records.append(
            _mk_decision(
                agent_id="sdk_no_trade_agent",
                ctx=ctx,
                action="NO_TRADE",
                exposure=0.0,
                confidence=0.9,
                reasoning="Replay demo abstain.",
                refs=["mtf_context_quality"],
            )
        )
        m_act, m_exp = _momentum_action(ctx)
        records.append(
            _mk_decision(
                agent_id="sdk_momentum_agent",
                ctx=ctx,
                action=m_act,
                exposure=m_exp,
                confidence=0.62,
                reasoning="Replay demo momentum heuristic.",
                refs=["trend_stack_15_60_240", "htf_15_trend_direction"],
            )
        )
        c_act, c_exp = _contrarian_action(ctx)
        records.append(
            _mk_decision(
                agent_id="sdk_contrarian_agent",
                ctx=ctx,
                action=c_act,
                exposure=c_exp,
                confidence=0.57,
                reasoning="Replay demo contrarian heuristic.",
                refs=["trend_stack_15_60_240", "htf_15_trend_direction"],
            )
        )

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=True, sort_keys=True) + "\n")

    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(_report(out=out, contexts_path=Path(args.contexts), rows=len(contexts), decisions=len(records)), encoding="utf-8")
    print(json.dumps({"status": "OK", "contexts_used": len(contexts), "decisions_written": len(records), "output": str(out)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

