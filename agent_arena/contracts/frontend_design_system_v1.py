from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class FrontendBrandGuidanceV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    brand_name: str = Field(min_length=2, max_length=120)
    tagline: str = Field(min_length=2, max_length=200)
    brand_positioning: str = Field(min_length=8, max_length=800)
    style_keywords: list[str] = Field(default_factory=list)
    anti_patterns: list[str] = Field(default_factory=list)
    dark_mode_first: bool = True
    hero_copy_requirements: list[str] = Field(default_factory=list)
    implementation_scope_notes: list[str] = Field(default_factory=list)


class FrontendColorTokenV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token_key: str = Field(min_length=3, max_length=120)
    hex_value: str = Field(min_length=4, max_length=16)
    usage: str = Field(min_length=3, max_length=500)
    contrast_role: Literal["background", "surface", "text", "accent", "status", "border", "overlay"]


class FrontendTypographyTokenV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token_key: str = Field(min_length=3, max_length=120)
    font_family: str = Field(min_length=3, max_length=200)
    font_size_px: int = Field(ge=10, le=120)
    font_weight: int = Field(ge=300, le=800)
    line_height: float = Field(ge=1.0, le=2.5)
    letter_spacing_em: float = Field(ge=-0.05, le=0.2)
    usage: str = Field(min_length=3, max_length=500)


class FrontendSpacingTokenV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token_key: str = Field(min_length=3, max_length=120)
    token_kind: Literal["space", "radius", "shadow"]
    value: str = Field(min_length=1, max_length=120)
    usage: str = Field(min_length=3, max_length=500)


class FrontendComponentStyleV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    component_key: str = Field(min_length=3, max_length=120)
    display_name: str = Field(min_length=3, max_length=180)
    intent: str = Field(min_length=3, max_length=700)
    container_tokens: list[str] = Field(default_factory=list)
    typography_tokens: list[str] = Field(default_factory=list)
    interaction_notes: list[str] = Field(default_factory=list)
    accessibility_notes: list[str] = Field(default_factory=list)
    safety_notes: list[str] = Field(default_factory=list)


class FrontendStatusStyleV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status_key: Literal["positive", "warning", "danger", "neutral"]
    label: str = Field(min_length=2, max_length=80)
    background_token: str = Field(min_length=3, max_length=120)
    border_token: str = Field(min_length=3, max_length=120)
    text_token: str = Field(min_length=3, max_length=120)
    accent_token: str = Field(min_length=3, max_length=120)
    usage: str = Field(min_length=3, max_length=500)


class FrontendDesignSystemV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.frontend_design_system.v1"] = "agent_arena.frontend_design_system.v1"
    generated_at: datetime
    design_system_hash: str = Field(min_length=8, max_length=200)
    brand_guidance: FrontendBrandGuidanceV1
    core_token_aliases: dict[str, str] = Field(default_factory=dict)
    color_tokens: list[FrontendColorTokenV1] = Field(default_factory=list)
    typography_tokens: list[FrontendTypographyTokenV1] = Field(default_factory=list)
    spacing_tokens: list[FrontendSpacingTokenV1] = Field(default_factory=list)
    layout_grid: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    dashboard_visual_hierarchy: list[str] = Field(default_factory=list)
    component_styles: list[FrontendComponentStyleV1] = Field(default_factory=list)
    status_styles: list[FrontendStatusStyleV1] = Field(default_factory=list)
    artifact_paths: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)


class FrontendDesignSystemManifestV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.frontend_design_system_manifest.v1"] = (
        "agent_arena.frontend_design_system_manifest.v1"
    )
    generated_at: datetime
    design_system_path: str
    component_style_count: int = Field(ge=1)
    color_token_count: int = Field(ge=1)
    design_system_hash: str = Field(min_length=8, max_length=200)
    manifest_hash: str = Field(min_length=8, max_length=200)


class FrontendDesignSystemBuildResultV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["agent_arena.frontend_design_system_build_result.v1"] = (
        "agent_arena.frontend_design_system_build_result.v1"
    )
    design_system: FrontendDesignSystemV1
    manifest: FrontendDesignSystemManifestV1
