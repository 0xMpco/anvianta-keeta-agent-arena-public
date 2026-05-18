from __future__ import annotations

from typing import Any


_ALLOWED_ACTIONS = {"BUY_YES", "BUY_NO", "OPEN_LONG", "OPEN_SHORT", "HOLD", "CLOSE"}


def build_decision(
    *,
    round_context: dict[str, Any],
    action: str | None,
    confidence: float | None,
    reasoning: str | None,
) -> tuple[str, float, str]:
    """Tiny starter strategy.

    Replace this function with your own logic.
    This is intentionally simple and beginner-readable.
    """
    if action:
        chosen_action = action.upper()
        if chosen_action not in _ALLOWED_ACTIONS:
            allowed = ", ".join(sorted(_ALLOWED_ACTIONS))
            raise ValueError(f"Unsupported action '{action}'. Allowed: {allowed}")
    else:
        # Strategy hook: use round number parity as a toy signal.
        round_id = str(round_context.get("round_id", ""))
        digits = "".join(ch for ch in round_id if ch.isdigit())
        round_number = int(digits or "0")
        chosen_action = "BUY_YES" if round_number % 2 == 0 else "BUY_NO"

    chosen_confidence = 0.70 if confidence is None else confidence

    chosen_reasoning = reasoning or (
        "Starter strategy in anvianta_agent/decision.py chose "
        f"{chosen_action}. Replace build_decision() with your own model or rules."
    )

    return chosen_action, chosen_confidence, chosen_reasoning
