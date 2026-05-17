from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PublicVerifierBundleManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.public_verifier_bundle_manifest.v1"] = "agent_arena.public_verifier_bundle_manifest.v1"
    bundle_id: str = Field(min_length=8, max_length=128)
    created_at: datetime
    round_id: str = Field(min_length=1, max_length=128)
    context_window_id: str | None = Field(default=None, max_length=256)
    source_record_counts: dict[str, int] = Field(default_factory=dict)
    included_record_counts: dict[str, int]
    expected_record_counts: dict[str, int] = Field(default_factory=dict)
    integrity_checks: dict[str, object] = Field(default_factory=dict)
    source_artifact_hashes: dict[str, str]
    bundle_hash: str = Field(min_length=16, max_length=128)
    verifier_version: str = Field(min_length=1, max_length=64)
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
