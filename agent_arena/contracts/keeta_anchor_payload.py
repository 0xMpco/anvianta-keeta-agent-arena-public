from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class KeetaAnchorSourceArtifactV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    required: bool = True


class KeetaAnchorPayloadV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # NOTE: this literal MUST NOT be renamed casually. The exact bytes of an
    # already-submitted payload include this string and form the on-network
    # metadata; changing it would invalidate verification of the live anchor
    # without a fresh setInfo submit. External ANVIANTA branding is conveyed
    # via the `project` field below and via receipt/submit artifacts.
    schema_version: Literal["agent_arena.keeta_anchor_payload.v1"] = "agent_arena.keeta_anchor_payload.v1"
    project: Literal["ANVIANTA"] = "ANVIANTA"
    anchor_type: Literal["ANVIANTA_PROOF_BUNDLE"] = "ANVIANTA_PROOF_BUNDLE"
    environment: Literal["keeta_testnet"] = "keeta_testnet"
    source_artifacts: list[KeetaAnchorSourceArtifactV1]
    aggregate_artifact_hash: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    created_at: datetime
    claim_level: Literal["sdk_state_payload_hash_confirmed_pending_submit"] = "sdk_state_payload_hash_confirmed_pending_submit"
    limitations: list[str]
