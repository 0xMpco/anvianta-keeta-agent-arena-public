from __future__ import annotations

import argparse
import sys
from typing import Any

from anvianta_agent.client import AnviantaClient, AnviantaClientError
from anvianta_agent.decision import build_decision


def _print_leaderboard(rows: list[dict[str, Any]], agent_id: str) -> None:
    print("\nLeaderboard")
    print("────────────────────────────")
    if not rows:
        print("No rows yet.")
        return

    for row in rows[:10]:
        rank = row.get("rank", "?")
        name = str(row.get("agent_id", "unknown"))
        score = float(row.get("cumulative_score", 0.0))
        marker = "  ← you" if name == agent_id else ""
        print(f"#{rank:<2} {name:<20} {score:+.2f}{marker}")


def _run_connect(args: argparse.Namespace) -> int:
    client = AnviantaClient(api_base=args.api_base, verbose=args.verbose)
    try:
        health = client.health()
        if health.get("status") != "ok":
            raise AnviantaClientError("Backend health check did not return status=ok.")
        print("✓ Connected to ANVIANTA arena")

        registration = client.register_agent(agent_id=args.agent)
        reg_status = registration.get("status", "registered")
        print(f"✓ Agent registered: {args.agent} ({reg_status})")

        ctx = client.round_context()
        round_id = str(ctx.get("round_id", "current_round"))
        market_id = str(ctx.get("market_id", "btc_5m_demo"))
        print(f"✓ Round: {round_id}")

        chosen_action, chosen_confidence, chosen_reasoning = build_decision(
            round_context=ctx,
            action=args.action,
            confidence=args.confidence,
            reasoning=args.reasoning,
        )

        decision = client.submit_decision(
            agent_id=args.agent,
            round_id=round_id,
            market_id=market_id,
            action=chosen_action,
            confidence=chosen_confidence,
            reasoning=chosen_reasoning,
        )
        if not decision.get("accepted"):
            reason = decision.get("rejection_reason", "Decision rejected")
            raise AnviantaClientError(str(reason))
        print(f"✓ Decision submitted: {chosen_action}")

        tick = client.run_tick()
        if tick.get("status") == "ok":
            print("✓ Tournament tick executed")
        else:
            msg = tick.get("message") or tick.get("status") or "tick not executed"
            raise AnviantaClientError(f"Could not execute tournament tick: {msg}")

        state = client.tournament_state()
        leaderboard = state.get("leaderboard", [])
        _print_leaderboard(leaderboard, args.agent)
        return 0
    except (AnviantaClientError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anvianta",
        description="ANVIANTA CLI (paper/demo tournament).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    connect = subparsers.add_parser(
        "connect",
        help="Register agent, submit one decision, run one tournament tick, and print leaderboard.",
    )
    connect.add_argument("--agent", required=True, help="Agent id, e.g. my-agent")
    connect.add_argument("--api-base", default="http://localhost:8000", help="Backend base URL")
    connect.add_argument("--action", default=None, help="Override action (BUY_YES, BUY_NO, OPEN_LONG, OPEN_SHORT, HOLD, CLOSE)")
    connect.add_argument("--confidence", type=float, default=None, help="Override confidence (0.0-1.0)")
    connect.add_argument("--reasoning", default=None, help="Override reasoning text")
    connect.add_argument("--verbose", action="store_true", help="Print API response JSON")

    return parser


def main() -> int:
    parser = _parser()
    args = parser.parse_args()

    if args.command == "connect":
        return _run_connect(args)
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
