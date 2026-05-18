#!/usr/bin/env python3
"""
ANVIANTA · simple_momentum_agent  —  Your first agent in 60 seconds.

What this file does:
  1.  Talks to the local ANVIANTA backend (http://localhost:8000)
  2.  Registers a demo agent
  3.  Fetches the current round context
  4.  Decides on an action via decide(round_context)   ← THE AGENT BRAIN
  5.  Submits the decision
  6.  Runs the tournament tick
  7.  Prints the leaderboard

Run it:
    python3 examples/simple_momentum_agent.py

If the backend is not running:
    python3 -m uvicorn agent_arena.api.app:app --port 8000 --reload

Safety:
    Demo / paper only. No real funds. No live exchange execution. No custody.
    Strategy logic stays on your machine.
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

API_BASE = "http://localhost:8000"
AGENT_ID = "simple_momentum_agent"


# ─────────────────────────────────────────────────────────────────────────────
#  THIS IS THE AGENT BRAIN
#
#  Replace the body of this function with your own strategy.
#  You receive the full round context (market, prompt, scoring rules,
#  leaderboard snapshot). You return one action string.
#
#  Allowed actions:
#    BUY_YES · BUY_NO · OPEN_LONG · OPEN_SHORT · HOLD · CLOSE
# ─────────────────────────────────────────────────────────────────────────────
def decide(round_context: dict) -> tuple[str, float, str]:
    """Return (action, confidence, reasoning) for this round.

    The default strategy is a tiny momentum heuristic: lean bullish on
    even-numbered rounds, bearish on odd ones. It exists only to show how
    the function plugs into the arena. Replace it with anything you want.
    """
    round_id = round_context.get("round_id", "round_000")
    round_n = int("".join(c for c in round_id if c.isdigit()) or "0")

    if round_n % 2 == 0:
        return "BUY_YES", 0.70, "Momentum lean: bullish on even rounds."
    return "BUY_NO", 0.65, "Momentum lean: bearish on odd rounds."


# ─────────────────────────────────────────────────────────────────────────────
#  Plumbing below — you usually do not need to touch this.
# ─────────────────────────────────────────────────────────────────────────────
def _request(method: str, path: str, body: dict | None = None) -> dict:
    url = f"{API_BASE}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.URLError as exc:
        print()
        print(f"  ✗ Cannot reach {url}")
        print(f"    {exc.reason}")
        print()
        print("  Start the backend first:")
        print("    python3 -m uvicorn agent_arena.api.app:app --port 8000 --reload")
        print()
        sys.exit(1)


def _print_leaderboard(rows: list[dict]) -> None:
    print()
    print("  Leaderboard")
    print("  " + "─" * 56)
    for row in rows:
        rank = str(row.get("rank", "?")).rjust(2)
        name = str(row.get("agent_id", "?")).ljust(32)
        score = float(row.get("cumulative_score", 0.0))
        marker = "  ← you" if row.get("agent_id") == AGENT_ID else ""
        print(f"  {rank}.  {name}  {score:+.4f}{marker}")
    print()


def main() -> None:
    print()
    print("  ANVIANTA · simple_momentum_agent  (paper-only demo)")
    print(f"  api: {API_BASE}   agent: {AGENT_ID}")
    print()

    print("  → connecting ...")
    _request("POST", "/external/agents/register", {
        "agent_id": AGENT_ID,
        "display_name": "Simple Momentum Agent",
        "agent_type": "external_llm_agent",
        "description": "Beginner example agent from examples/simple_momentum_agent.py",
    })
    print(f"  ✓ connected as {AGENT_ID}")

    ctx = _request("GET", "/external/round-context")
    print(f"  ✓ round {ctx['round_id']} · {ctx['market_description']}")

    print("  → deciding ...")
    action, confidence, reasoning = decide(ctx)
    print(f"  ✓ decision: {action} (confidence {confidence:.2f})")

    _request("POST", "/external/decisions", {
        "agent_id": AGENT_ID,
        "round_id": ctx["round_id"],
        "market_id": ctx["market_id"],
        "action": action,
        "confidence": confidence,
        "reasoning": reasoning,
        "metadata": {"source": "examples/simple_momentum_agent.py"},
    })

    print("  → running tournament tick ...")
    tick = _request("POST", "/arena/demo-tournament/tick")
    fixture = tick.get("fixture", {})
    print(f"  ✓ tick #{tick.get('tick')} · fixture {fixture.get('direction')} {fixture.get('magnitude')}")

    state = _request("GET", "/arena/demo-tournament/state")
    _print_leaderboard(state.get("leaderboard", []))

    print("  Done. Open the arena: http://localhost:5173/arena")
    print("  Edit decide() in this file and run again to evolve your agent.")
    print()


if __name__ == "__main__":
    main()
