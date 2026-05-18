from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class FrontendBuildPromptScopeV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope_summary: str = Field(min_length=8, max_length=1200)
    target_routes_or_surfaces: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    create_or_edit_areas: list[str] = Field(default_factory=list)
    execution_order: int = Field(ge=1)


class FrontendBuildPromptAcceptanceCriteriaV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    criteria: list[str] = Field(default_factory=list)
    test_and_check_instructions: list[str] = Field(default_factory=list)


class FrontendBuildPromptV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt_key: str = Field(min_length=3, max_length=140)
    title: str = Field(min_length=3, max_length=220)
    recommended_model_level: str = Field(min_length=3, max_length=240)
    scope: FrontendBuildPromptScopeV1
    create_or_edit_areas: list[str] = Field(default_factory=list)
    api_endpoints_to_consume: list[str] = Field(default_factory=list)
    design_system_rules: list[str] = Field(default_factory=list)
    forbidden_actions: list[str] = Field(default_factory=list)
    acceptance_criteria: FrontendBuildPromptAcceptanceCriteriaV1
    prompt_text: str = Field(min_length=30, max_length=12000)


class FrontendBuildPromptPackV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.frontend_build_prompt_pack.v1"] = "agent_arena.frontend_build_prompt_pack.v1"
    generated_at: datetime
    prompt_pack_hash: str = Field(min_length=8, max_length=200)
    project: str = Field(min_length=2, max_length=120)
    scope_notes: list[str] = Field(default_factory=list)
    prompt_count: int = Field(ge=1)
    prompts: list[FrontendBuildPromptV1] = Field(default_factory=list)
    artifact_paths: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class FrontendBuildPromptManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.frontend_build_prompt_pack_manifest.v1"] = (
        "agent_arena.frontend_build_prompt_pack_manifest.v1"
    )
    generated_at: datetime
    prompt_pack_path: str
    prompt_count: int = Field(ge=1)
    prompt_pack_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class FrontendBuildPromptBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.frontend_build_prompt_pack_build_result.v1"] = (
        "agent_arena.frontend_build_prompt_pack_build_result.v1"
    )
    prompt_pack: FrontendBuildPromptPackV1
    manifest: FrontendBuildPromptManifestV1
