from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ArtifactAnchorStatusV1 = Literal["NOT_ANCHORED", "LOCAL_ONLY", "FUTURE_ANCHOR_CANDIDATE"]


class ArtifactReferenceV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.artifact_reference.v1"] = "agent_arena.artifact_reference.v1"
    artifact_type: str = Field(min_length=3, max_length=128)
    artifact_id: str = Field(min_length=3, max_length=200)
    path: str | None = Field(default=None, max_length=2000)
    artifact_hash: str = Field(min_length=16, max_length=128)
    created_at: datetime | None = None
    artifact_schema_version: str | None = Field(default=None, max_length=200)
    anchor_status: ArtifactAnchorStatusV1 = "LOCAL_ONLY"
    limitations: list[str] = Field(default_factory=list)


class ArtifactProvenanceEdgeV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.artifact_provenance_edge.v1"] = "agent_arena.artifact_provenance_edge.v1"
    from_artifact_id: str = Field(min_length=3, max_length=200)
    to_artifact_id: str = Field(min_length=3, max_length=200)
    relationship: str = Field(min_length=3, max_length=128)


class ArtifactProvenanceGraphV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.artifact_provenance_graph.v1"] = "agent_arena.artifact_provenance_graph.v1"
    graph_id: str = Field(min_length=8, max_length=128)
    generated_at: datetime
    graph_hash: str = Field(min_length=16, max_length=128)
    root_artifact_id: str = Field(min_length=3, max_length=200)
    references: list[ArtifactReferenceV1] = Field(default_factory=list)
    edges: list[ArtifactProvenanceEdgeV1] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
