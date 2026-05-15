from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any


EXCLUDED_HASH_FIELDS = {"payload_hash", "signature", "public_key_id"}


def canonical_payload_dict(payload: Mapping[str, Any], *, exclude_fields: set[str] | None = None) -> dict[str, Any]:
    exclude = EXCLUDED_HASH_FIELDS if exclude_fields is None else exclude_fields
    return {str(key): value for key, value in payload.items() if key not in exclude}


def canonical_json_bytes(payload: Mapping[str, Any], *, exclude_fields: set[str] | None = None) -> bytes:
    canonical = canonical_payload_dict(payload, exclude_fields=exclude_fields)
    text = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text.encode("utf-8")


def decision_payload_hash(payload: Mapping[str, Any], *, exclude_fields: set[str] | None = None) -> str:
    digest = hashlib.sha256(canonical_json_bytes(payload, exclude_fields=exclude_fields)).hexdigest()
    return f"sha256:{digest}"
