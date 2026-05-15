from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class KeetaProofAnchorV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.keeta_anchor.v1"] = "agent_arena.keeta_anchor.v1"
    network: Literal["KEETA"] = "KEETA"
    environment: Literal["local_spec", "testnet_placeholder", "mainnet_placeholder"] = "local_spec"
    anchor_type: Literal["ROUND_MANIFEST", "MANIFEST_CHAIN_CHECKPOINT", "REPLAY_ROUND"] = "ROUND_MANIFEST"
    round_id: str | None = None
    round_manifest_hash: str
    manifest_chain_latest_hash: str | None = None
    manifest_chain_index: int | None = None
    source_manifest_path: str
    source_manifest_sha256: str
    source_chain_path: str | None = None
    source_chain_sha256: str | None = None
    payload: dict[str, Any]
    payload_hash: str
    created_at: datetime
    tx_status: Literal["NOT_SUBMITTED"] = "NOT_SUBMITTED"
    tx_hash: str | None = None
    notes: list[str]

