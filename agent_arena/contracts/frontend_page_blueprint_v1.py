from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class FrontendDataDependencyV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dependency_key: str = Field(min_length=3, max_length=120)
    method: Literal["GET"]
    endpoint_path: str = Field(min_length=3, max_length=240)
    purpose: str = Field(min_length=3, max_length=600)
    required: bool = True
    expected_top_level_fields: list[str] = Field(default_factory=list)


class FrontendStateBlueprintV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state_key: Literal["loading", "empty", "error", "ready"]
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=800)
    user_copy: str = Field(min_length=3, max_length=800)


class FrontendCtaBlueprintV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cta_key: str = Field(min_length=3, max_length=120)
    label: str = Field(min_length=1, max_length=120)
    enabled: bool
    enabled_condition: str = Field(min_length=3, max_length=600)
    disabled_reason: str | None = Field(default=None, max_length=800)
    safety_note: str | None = Field(default=None, max_length=800)


class FrontendComponentBlueprintV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    component_key: str = Field(min_length=3, max_length=120)
    title: str = Field(min_length=3, max_length=200)
    purpose: str = Field(min_length=3, max_length=800)
    visual_priority: Literal["high", "medium", "low"]
    data_dependencies: list[FrontendDataDependencyV1] = Field(default_factory=list)
    state_blueprints: list[FrontendStateBlueprintV1] = Field(default_factory=list)
    ctas: list[FrontendCtaBlueprintV1] = Field(default_factory=list)
    rendering_notes: list[str] = Field(default_factory=list)
    safety_copy: list[str] = Field(default_factory=list)


class FrontendPageSectionV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page_key: str = Field(min_length=3, max_length=120)
    page_title: str = Field(min_length=3, max_length=200)
    route_suggestion: str = Field(min_length=1, max_length=240)
    purpose: str = Field(min_length=3, max_length=800)
    visual_priority: Literal["high", "medium", "low"]
    primary_endpoints: list[FrontendDataDependencyV1] = Field(default_factory=list)
    required_sections: list[str] = Field(default_factory=list)
    components: list[FrontendComponentBlueprintV1] = Field(default_factory=list)
    loading_state: FrontendStateBlueprintV1
    empty_state: FrontendStateBlueprintV1
    error_state: FrontendStateBlueprintV1
    page_safety_copy: list[str] = Field(default_factory=list)
    page_ctas: list[FrontendCtaBlueprintV1] = Field(default_factory=list)


class FrontendPageBlueprintV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.frontend_page_blueprint.v1"] = "agent_arena.frontend_page_blueprint.v1"
    generated_at: datetime
    blueprint_hash: str = Field(min_length=8, max_length=200)
    recommended_primary_data_source: str = Field(min_length=3, max_length=240)
    page_count: int = Field(ge=1)
    pages: list[FrontendPageSectionV1] = Field(default_factory=list)
    global_safety_copy: list[str] = Field(default_factory=list)
    known_local_only_limitations: list[str] = Field(default_factory=list)
    artifact_paths: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class FrontendPageBlueprintManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.frontend_page_blueprint_manifest.v1"] = (
        "agent_arena.frontend_page_blueprint_manifest.v1"
    )
    generated_at: datetime
    blueprint_path: str
    page_count: int = Field(ge=1)
    blueprint_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class FrontendPageBlueprintBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.frontend_page_blueprint_build_result.v1"] = (
        "agent_arena.frontend_page_blueprint_build_result.v1"
    )
    blueprint: FrontendPageBlueprintV1
    manifest: FrontendPageBlueprintManifestV1
