from __future__ import annotations

import os
import time
from dataclasses import dataclass

from fastapi import Request


@dataclass(frozen=True)
class ApiGuardConfig:
    api_mode: str
    external_api_key: str | None
    rate_limit_enabled: bool
    rate_limit_per_minute: int


_GUARDED_PREFIXES = (
    "/external/",
    "/registration/",
)


_RATE_LIMIT_BUCKETS: dict[str, list[float]] = {}


def _env_flag(name: str, *, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def load_api_guard_config() -> ApiGuardConfig:
    mode = os.getenv("ANVIANTA_API_MODE", "demo").strip().lower() or "demo"
    if mode not in {"demo", "restricted"}:
        mode = "demo"
    raw_limit = os.getenv("ANVIANTA_RATE_LIMIT_PER_MINUTE", "60").strip()
    try:
        per_minute = max(1, int(raw_limit))
    except ValueError:
        per_minute = 60
    return ApiGuardConfig(
        api_mode=mode,
        external_api_key=(os.getenv("ANVIANTA_EXTERNAL_API_KEY") or "").strip() or None,
        rate_limit_enabled=_env_flag("ANVIANTA_RATE_LIMIT_ENABLED", default=False),
        rate_limit_per_minute=per_minute,
    )


def is_guarded_path(path: str) -> bool:
    return any(path.startswith(prefix) for prefix in _GUARDED_PREFIXES)


def extract_client_id(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    xff = request.headers.get("x-forwarded-for", "").strip()
    if xff:
        return xff.split(",")[0].strip() or "unknown"
    return "unknown"


def check_rate_limit(*, client_id: str, per_minute: int, now: float | None = None) -> bool:
    ts_now = time.time() if now is None else now
    window_start = ts_now - 60.0
    bucket = _RATE_LIMIT_BUCKETS.setdefault(client_id, [])
    bucket[:] = [ts for ts in bucket if ts >= window_start]
    if len(bucket) >= per_minute:
        return False
    bucket.append(ts_now)
    return True


def reset_rate_limiter() -> None:
    _RATE_LIMIT_BUCKETS.clear()
