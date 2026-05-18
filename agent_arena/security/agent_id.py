from __future__ import annotations

import re

AGENT_ID_PATTERN = r"^[a-zA-Z0-9_-]{3,64}$"
_AGENT_ID_RE = re.compile(AGENT_ID_PATTERN, flags=re.ASCII)


def validate_agent_id(agent_id: str, *, field_name: str = "agent_id") -> str:
    if not isinstance(agent_id, str):
        raise ValueError(f"{field_name} must be a string")
    if _AGENT_ID_RE.fullmatch(agent_id) is None:
        raise ValueError(
            f"{field_name} must match {AGENT_ID_PATTERN} (ASCII letters/digits/_/- only, length 3-64)"
        )
    return agent_id
