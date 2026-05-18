from __future__ import annotations

import uuid
from collections import deque
from datetime import UTC, datetime
from typing import Any


MAX_ACTIVITY_EVENTS = 50
DEFAULT_ACTIVITY_SOURCE = "demo_tournament_runtime"
_EVENTS: deque[dict[str, Any]] = deque(maxlen=MAX_ACTIVITY_EVENTS)


def _utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def reset_activity_feed() -> None:
    _EVENTS.clear()


def log_activity_event(
    *,
    event_type: str,
    label: str,
    details: dict[str, Any] | None = None,
    agent_id: str | None = None,
    demo_mode: bool = True,
    source: str = DEFAULT_ACTIVITY_SOURCE,
) -> dict[str, Any]:
    event = {
        "event_id": f"evt_{uuid.uuid4().hex[:12]}",
        "timestamp": _utc_now(),
        "type": event_type,
        "agent_id": agent_id,
        "label": label,
        "details": details or {},
        "demo_mode": bool(demo_mode),
    }
    _EVENTS.appendleft(event)
    return event


def list_activity_events() -> dict[str, Any]:
    return {
        "events": list(_EVENTS),
        "source": DEFAULT_ACTIVITY_SOURCE,
        "demo_mode": True,
    }
