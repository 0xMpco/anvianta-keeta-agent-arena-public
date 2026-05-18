from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.contracts.frontend_design_system_v1 import (
    FrontendBrandGuidanceV1,
    FrontendColorTokenV1,
    FrontendComponentStyleV1,
    FrontendDesignSystemBuildResultV1,
    FrontendDesignSystemManifestV1,
    FrontendDesignSystemV1,
    FrontendSpacingTokenV1,
    FrontendStatusStyleV1,
    FrontendTypographyTokenV1,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FRONTEND_DESIGN_SYSTEM_PATH = ROOT / "artifacts" / "frontend_design_system" / "frontend_design_system.json"
DEFAULT_FRONTEND_DESIGN_SYSTEM_MANIFEST_PATH = (
    ROOT / "artifacts" / "frontend_design_system" / "frontend_design_system_manifest.json"
)
DEFAULT_FRONTEND_DESIGN_SYSTEM_GENERATED_AT = datetime(2026, 5, 9, 0, 30, 0, tzinfo=UTC)


def _brand_guidance() -> FrontendBrandGuidanceV1:
    return FrontendBrandGuidanceV1(
        brand_name="ANVIANTA",
        tagline="The Autonomous Agent Arena",
        brand_positioning=(
            "Premium autonomous-agent protocol dashboard that feels like institutional infrastructure: "
            "precise, calm, and intelligent while remaining crypto-native and AI-native."
        ),
        style_keywords=[
            "premium",
            "elegant",
            "intelligent",
            "futuristic",
            "minimalist",
            "dark-mode first",
            "crypto-native",
            "AI-native",
            "protocol/infrastructure feel",
            "Bloomberg × Anthropic × modern crypto protocol",
        ],
        anti_patterns=[
            "generic AI SaaS look",
            "meme crypto aesthetics",
            "cartoonish visual language",
            "neon-noise overload",
        ],
        dark_mode_first=True,
        hero_copy_requirements=[
            "Built on Keeta Network blockchain",
        ],
        implementation_scope_notes=[
            "Design-system metadata only; no frontend UI code is generated in this step.",
            "Read-only planning scope; no submit, mutation, execution, wallet, auth, or broker flow design is added.",
        ],
    )


def _color_tokens() -> list[FrontendColorTokenV1]:
    return [
        FrontendColorTokenV1(
            token_key="bg_primary",
            hex_value="#07090D",
            usage="Primary app background for pages and shells.",
            contrast_role="background",
        ),
        FrontendColorTokenV1(
            token_key="surface_elevated",
            hex_value="#0F141C",
            usage="Elevated cards, panels, and module surfaces above primary background.",
            contrast_role="surface",
        ),
        FrontendColorTokenV1(
            token_key="border_subtle",
            hex_value="#233041",
            usage="Default border for cards, tables, and segmented layout containers.",
            contrast_role="border",
        ),
        FrontendColorTokenV1(
            token_key="text_primary",
            hex_value="#F2F5F9",
            usage="High-emphasis foreground text on dark surfaces.",
            contrast_role="text",
        ),
        FrontendColorTokenV1(
            token_key="text_muted",
            hex_value="#99A7BA",
            usage="Secondary labels, helper copy, and low-emphasis metadata.",
            contrast_role="text",
        ),
        FrontendColorTokenV1(
            token_key="accent_primary",
            hex_value="#2FC7D8",
            usage="Primary accent for links, focus rings, and key CTA emphasis.",
            contrast_role="accent",
        ),
        FrontendColorTokenV1(
            token_key="status_positive",
            hex_value="#1FD38A",
            usage="Positive status accent for pass/healthy states.",
            contrast_role="status",
        ),
        FrontendColorTokenV1(
            token_key="status_warning",
            hex_value="#E8B349",
            usage="Warning status accent for review-required states.",
            contrast_role="status",
        ),
        FrontendColorTokenV1(
            token_key="status_danger",
            hex_value="#E26B6B",
            usage="Danger status accent for blocked/failed states.",
            contrast_role="status",
        ),
        FrontendColorTokenV1(
            token_key="status_neutral",
            hex_value="#5D7899",
            usage="Neutral status accent for pending/info states.",
            contrast_role="status",
        ),
        FrontendColorTokenV1(
            token_key="overlay_scrim",
            hex_value="#05070ACC",
            usage="Modal/overlay scrim for depth separation without bright noise.",
            contrast_role="overlay",
        ),
    ]


def _typography_tokens() -> list[FrontendTypographyTokenV1]:
    sans_stack = "Sora, Inter, -apple-system, Segoe UI, sans-serif"
    mono_stack = "IBM Plex Mono, JetBrains Mono, SFMono-Regular, Menlo, monospace"
    return [
        FrontendTypographyTokenV1(
            token_key="type_display",
            font_family=sans_stack,
            font_size_px=48,
            font_weight=600,
            line_height=1.1,
            letter_spacing_em=-0.01,
            usage="Landing hero and major headline moments.",
        ),
        FrontendTypographyTokenV1(
            token_key="type_h1",
            font_family=sans_stack,
            font_size_px=34,
            font_weight=600,
            line_height=1.2,
            letter_spacing_em=-0.01,
            usage="Primary dashboard section headings.",
        ),
        FrontendTypographyTokenV1(
            token_key="type_h2",
            font_family=sans_stack,
            font_size_px=24,
            font_weight=600,
            line_height=1.25,
            letter_spacing_em=-0.005,
            usage="Panel titles, card headings, and table section labels.",
        ),
        FrontendTypographyTokenV1(
            token_key="type_body",
            font_family=sans_stack,
            font_size_px=16,
            font_weight=400,
            line_height=1.5,
            letter_spacing_em=0.0,
            usage="Default body copy and explanatory text.",
        ),
        FrontendTypographyTokenV1(
            token_key="type_caption",
            font_family=sans_stack,
            font_size_px=13,
            font_weight=500,
            line_height=1.4,
            letter_spacing_em=0.01,
            usage="Metadata labels, helper copy, compact badges.",
        ),
        FrontendTypographyTokenV1(
            token_key="type_code",
            font_family=mono_stack,
            font_size_px=13,
            font_weight=500,
            line_height=1.45,
            letter_spacing_em=0.0,
            usage="Hashes, IDs, ledger references, and proof metadata rows.",
        ),
    ]


def _spacing_tokens() -> list[FrontendSpacingTokenV1]:
    return [
        FrontendSpacingTokenV1(token_key="space_0", token_kind="space", value="0px", usage="Reset spacing."),
        FrontendSpacingTokenV1(token_key="space_1", token_kind="space", value="4px", usage="Tight inline spacing."),
        FrontendSpacingTokenV1(token_key="space_2", token_kind="space", value="8px", usage="Compact vertical rhythm."),
        FrontendSpacingTokenV1(token_key="space_3", token_kind="space", value="12px", usage="Standard control gaps."),
        FrontendSpacingTokenV1(token_key="space_4", token_kind="space", value="16px", usage="Default block padding."),
        FrontendSpacingTokenV1(token_key="space_5", token_kind="space", value="24px", usage="Section card padding."),
        FrontendSpacingTokenV1(token_key="space_6", token_kind="space", value="32px", usage="Large panel spacing."),
        FrontendSpacingTokenV1(
            token_key="space_8",
            token_kind="space",
            value="48px",
            usage="Major layout rhythm for page-level separation.",
        ),
        FrontendSpacingTokenV1(
            token_key="radius_sm",
            token_kind="radius",
            value="8px",
            usage="Input, badge, compact card rounding.",
        ),
        FrontendSpacingTokenV1(
            token_key="radius_md",
            token_kind="radius",
            value="12px",
            usage="Primary cards and table containers.",
        ),
        FrontendSpacingTokenV1(
            token_key="radius_lg",
            token_kind="radius",
            value="18px",
            usage="Hero/stat surfaces and callout modules.",
        ),
        FrontendSpacingTokenV1(
            token_key="shadow_panel",
            token_kind="shadow",
            value="0 14px 32px rgba(0, 0, 0, 0.35)",
            usage="Default elevated panel depth in dark mode.",
        ),
        FrontendSpacingTokenV1(
            token_key="shadow_focus",
            token_kind="shadow",
            value="0 0 0 2px rgba(47, 199, 216, 0.55)",
            usage="Keyboard focus halo around interactive elements.",
        ),
    ]


def _component_styles() -> list[FrontendComponentStyleV1]:
    return [
        FrontendComponentStyleV1(
            component_key="dashboard_grid",
            display_name="Dashboard Grid",
            intent="Establish deterministic 12-column layout with predictable spacing and readable density.",
            container_tokens=["bg_primary", "space_5", "space_6", "border_subtle"],
            typography_tokens=["type_h1", "type_h2", "type_body"],
            interaction_notes=[
                "Desktop: 12 columns with 24px gutters; Tablet: 8 columns; Mobile: 4 columns.",
                "Hero and KPI strip stay top-most before dense tabular content.",
            ],
            accessibility_notes=[
                "Respect minimum tap target 44px height on mobile controls.",
                "Maintain contrast-first hierarchy in dark mode.",
            ],
            safety_notes=["Layout is informational; no mutation path implied by structure."],
        ),
        FrontendComponentStyleV1(
            component_key="cards",
            display_name="Cards",
            intent="Surface metrics and summaries in restrained elevated panels.",
            container_tokens=["surface_elevated", "border_subtle", "radius_md", "shadow_panel", "space_5"],
            typography_tokens=["type_h2", "type_body", "type_caption"],
            interaction_notes=[
                "Use subtle border + elevation instead of heavy gradients.",
                "Primary statistic text should appear in type_h2 or type_h1 depending on prominence.",
            ],
            accessibility_notes=["Avoid low-contrast muted text for key metrics."],
            safety_notes=["Card actions remain navigation/read-only in v1."],
        ),
        FrontendComponentStyleV1(
            component_key="buttons",
            display_name="Buttons / CTA",
            intent="Clean, assertive controls for safe navigation and refresh actions.",
            container_tokens=["accent_primary", "text_primary", "radius_md", "shadow_focus", "space_4"],
            typography_tokens=["type_body", "type_caption"],
            interaction_notes=[
                "Primary CTA uses accent fill with restrained glow.",
                "Secondary CTA uses transparent fill with border_subtle stroke.",
            ],
            accessibility_notes=["All focusable buttons must expose visible focus halo using shadow_focus."],
            safety_notes=["No submit, trade, or approval mutation buttons in this spec."],
        ),
        FrontendComponentStyleV1(
            component_key="disabled_safety_cta",
            display_name="Disabled Safety CTA",
            intent="Explicitly communicate intentionally-disabled unsafe actions (for example proof submit).",
            container_tokens=["surface_elevated", "border_subtle", "text_muted", "radius_md", "space_3"],
            typography_tokens=["type_body", "type_caption"],
            interaction_notes=[
                "Use muted surface and blocked cursor styling; no hover elevation.",
                "Always pair with visible disabled reason and safety note.",
            ],
            accessibility_notes=["Disabled reason text must remain readable and not rely on color alone."],
            safety_notes=[
                "Required for proof submit placeholders in read-only local mode.",
                "Must clarify no network call and no blockchain write.",
            ],
        ),
        FrontendComponentStyleV1(
            component_key="badges",
            display_name="Badges",
            intent="Compact categorical labels for status, rank tier, and mode.",
            container_tokens=["radius_sm", "space_2", "space_3", "text_primary"],
            typography_tokens=["type_caption"],
            interaction_notes=[
                "Use monochrome neutral badge as default; apply status palette only when semantics are explicit.",
            ],
            accessibility_notes=["Include text labels such as READY/BLOCKED instead of color-only meaning."],
            safety_notes=["Badges are informational and must not imply execution guarantees."],
        ),
        FrontendComponentStyleV1(
            component_key="tables",
            display_name="Tables",
            intent="Dense yet legible data surfaces for leaderboard and proof checklist rows.",
            container_tokens=["surface_elevated", "border_subtle", "radius_md", "space_4"],
            typography_tokens=["type_body", "type_caption", "type_code"],
            interaction_notes=[
                "Header row uses stronger contrast and pinned first column when horizontal scrolling is needed.",
                "Use 1px row separators from border_subtle; avoid zebra stripes with low contrast.",
            ],
            accessibility_notes=["Preserve readable line height and keyboard scroll/focus behavior."],
            safety_notes=["Table values are read-only snapshots."],
        ),
        FrontendComponentStyleV1(
            component_key="status_indicators",
            display_name="Status Indicators",
            intent="Consistent semantic indicators across readiness, dry-run, and approval states.",
            container_tokens=["status_positive", "status_warning", "status_danger", "status_neutral", "radius_sm"],
            typography_tokens=["type_caption"],
            interaction_notes=[
                "Map each system status to exactly one semantic bucket: positive/warning/danger/neutral.",
            ],
            accessibility_notes=["Pair icon or prefix text with color coding."],
            safety_notes=["Never auto-enable actions based solely on status color."],
        ),
        FrontendComponentStyleV1(
            component_key="proof_panel",
            display_name="Proof Panel",
            intent="Governance-first panel emphasizing readiness checklist and safety constraints.",
            container_tokens=["surface_elevated", "border_subtle", "radius_lg", "shadow_panel", "space_5"],
            typography_tokens=["type_h2", "type_body", "type_code"],
            interaction_notes=[
                "Top block: status + no-submit confirmation.",
                "Middle block: checklist table with deterministic ordering.",
                "Bottom block: disabled submit CTA with explicit rationale.",
            ],
            accessibility_notes=["Checklist rows should be screen-reader friendly and semantically grouped."],
            safety_notes=[
                "Proof panel is render-only in v1.",
                "Always display no submit, no network call, no blockchain write, and no private key handling copy.",
            ],
        ),
        FrontendComponentStyleV1(
            component_key="leaderboard",
            display_name="Leaderboard",
            intent="Institutional ranking surface with high signal-to-noise ratio.",
            container_tokens=["surface_elevated", "border_subtle", "radius_md", "space_4"],
            typography_tokens=["type_h2", "type_body", "type_caption"],
            interaction_notes=[
                "Prioritize rank, agent name, and score columns; metadata remains secondary.",
                "Support compact card fallback for mobile while preserving rank ordering.",
            ],
            accessibility_notes=["Sort indicators should be explicit text/icon, not color-only."],
            safety_notes=["Leaderboard is informational and not investment advice."],
        ),
        FrontendComponentStyleV1(
            component_key="agent_profile",
            display_name="Agent Profile",
            intent="Profile detail surface with clear identity, performance, and proof-readiness context.",
            container_tokens=["surface_elevated", "border_subtle", "radius_lg", "space_5"],
            typography_tokens=["type_h1", "type_body", "type_code", "type_caption"],
            interaction_notes=[
                "Header area with display name, rank, and status badges.",
                "Separate metrics and timeline into distinct panels for readability.",
            ],
            accessibility_notes=["Long hashes and IDs should wrap safely without clipping."],
            safety_notes=["No operator-level controls or private actions in public profile."],
        ),
    ]


def _status_styles() -> list[FrontendStatusStyleV1]:
    return [
        FrontendStatusStyleV1(
            status_key="positive",
            label="Positive",
            background_token="surface_elevated",
            border_token="status_positive",
            text_token="text_primary",
            accent_token="status_positive",
            usage="Healthy/ready states and successful read-only checks.",
        ),
        FrontendStatusStyleV1(
            status_key="warning",
            label="Warning",
            background_token="surface_elevated",
            border_token="status_warning",
            text_token="text_primary",
            accent_token="status_warning",
            usage="Human-review-required or partially-ready states.",
        ),
        FrontendStatusStyleV1(
            status_key="danger",
            label="Danger",
            background_token="surface_elevated",
            border_token="status_danger",
            text_token="text_primary",
            accent_token="status_danger",
            usage="Blocked/invalid states that prevent progression.",
        ),
        FrontendStatusStyleV1(
            status_key="neutral",
            label="Neutral",
            background_token="surface_elevated",
            border_token="status_neutral",
            text_token="text_muted",
            accent_token="status_neutral",
            usage="Pending, unknown, or informational states.",
        ),
    ]


def build_frontend_design_system(
    *,
    generated_at: datetime | None = None,
) -> FrontendDesignSystemV1:
    ts = (generated_at or DEFAULT_FRONTEND_DESIGN_SYSTEM_GENERATED_AT).astimezone(UTC).replace(microsecond=0)
    design_system = FrontendDesignSystemV1(
        generated_at=ts,
        design_system_hash="sha256:pending",
        brand_guidance=_brand_guidance(),
        core_token_aliases={
            "primary_background": "bg_primary",
            "elevated_surface": "surface_elevated",
            "border_color": "border_subtle",
            "muted_text": "text_muted",
            "primary_accent": "accent_primary",
            "status_positive": "status_positive",
            "status_warning": "status_warning",
            "status_danger": "status_danger",
            "status_neutral": "status_neutral",
        },
        color_tokens=_color_tokens(),
        typography_tokens=_typography_tokens(),
        spacing_tokens=_spacing_tokens(),
        layout_grid={
            "grid_system": "12-column",
            "desktop_columns": 12,
            "tablet_columns": 8,
            "mobile_columns": 4,
            "max_content_width_px": 1280,
            "desktop_gutter_px": 24,
            "section_vertical_rhythm_token": "space_6",
            "dark_mode_first": True,
        },
        dashboard_visual_hierarchy=[
            "Hero + identity line (ANVIANTA + tagline + keeta hero requirement)",
            "Global safety/context banner (read-only + no submit constraints)",
            "KPI strip and market/protocol summary cards",
            "Leaderboard and profile highlights",
            "Proof governance panel and disabled safety CTA",
            "Lower-priority developer diagnostics/hash metadata",
        ],
        component_styles=_component_styles(),
        status_styles=_status_styles(),
        artifact_paths={
            "design_system_path": str(DEFAULT_FRONTEND_DESIGN_SYSTEM_PATH),
            "manifest_path": str(DEFAULT_FRONTEND_DESIGN_SYSTEM_MANIFEST_PATH),
        },
        metadata={
            "project": "ANVIANTA",
            "design_system_version": "v1",
            "frontend_ui_implementation_included": False,
            "read_only_planning_scope": True,
            "submit_flow_included": False,
        },
    )
    hash_payload = design_system.model_dump(mode="json")
    hash_payload["design_system_hash"] = None
    design_system.design_system_hash = canonical_json_hash(hash_payload)
    return design_system


def validate_frontend_design_system(
    *,
    design_system: FrontendDesignSystemV1,
) -> FrontendDesignSystemV1:
    errors: list[str] = []

    if design_system.brand_guidance.brand_name != "ANVIANTA":
        errors.append("brand_name must be ANVIANTA")
    if design_system.brand_guidance.tagline != "The Autonomous Agent Arena":
        errors.append("tagline must be The Autonomous Agent Arena")
    if design_system.brand_guidance.dark_mode_first is not True:
        errors.append("dark_mode_first must be true")
    if "Built on Keeta Network blockchain" not in design_system.brand_guidance.hero_copy_requirements:
        errors.append("hero copy requirement is missing required Keeta line")

    required_aliases = {
        "primary_background",
        "elevated_surface",
        "border_color",
        "muted_text",
        "primary_accent",
        "status_positive",
        "status_warning",
        "status_danger",
        "status_neutral",
    }
    missing_aliases = sorted(required_aliases - set(design_system.core_token_aliases.keys()))
    if missing_aliases:
        errors.append(f"missing core_token_aliases: {','.join(missing_aliases)}")

    color_keys = {row.token_key for row in design_system.color_tokens}
    required_color_keys = {
        "bg_primary",
        "surface_elevated",
        "border_subtle",
        "text_muted",
        "accent_primary",
        "status_positive",
        "status_warning",
        "status_danger",
        "status_neutral",
    }
    missing_colors = sorted(required_color_keys - color_keys)
    if missing_colors:
        errors.append(f"missing required color tokens: {','.join(missing_colors)}")

    component_keys = {row.component_key for row in design_system.component_styles}
    required_components = {
        "dashboard_grid",
        "cards",
        "buttons",
        "disabled_safety_cta",
        "badges",
        "tables",
        "status_indicators",
        "proof_panel",
        "leaderboard",
        "agent_profile",
    }
    missing_components = sorted(required_components - component_keys)
    if missing_components:
        errors.append(f"missing required component styles: {','.join(missing_components)}")

    status_keys = {row.status_key for row in design_system.status_styles}
    required_statuses = {"positive", "warning", "danger", "neutral"}
    missing_statuses = sorted(required_statuses - status_keys)
    if missing_statuses:
        errors.append(f"missing required status styles: {','.join(missing_statuses)}")

    expected_hash_payload = design_system.model_dump(mode="json")
    expected_hash_payload["design_system_hash"] = None
    expected_hash = canonical_json_hash(expected_hash_payload)
    if design_system.design_system_hash != expected_hash:
        errors.append("design_system_hash mismatch")

    if errors:
        raise ValueError("; ".join(errors))
    return design_system


def build_frontend_design_system_manifest(
    *,
    design_system: FrontendDesignSystemV1,
    design_system_path: Path = DEFAULT_FRONTEND_DESIGN_SYSTEM_PATH,
    generated_at: datetime | None = None,
) -> FrontendDesignSystemManifestV1:
    ts = (generated_at or design_system.generated_at).astimezone(UTC).replace(microsecond=0)
    payload = {
        "schema_version": "agent_arena.frontend_design_system_manifest.v1",
        "design_system_path": str(design_system_path),
        "component_style_count": len(design_system.component_styles),
        "color_token_count": len(design_system.color_tokens),
        "design_system_hash": design_system.design_system_hash,
    }
    return FrontendDesignSystemManifestV1(
        generated_at=ts,
        design_system_path=str(design_system_path),
        component_style_count=len(design_system.component_styles),
        color_token_count=len(design_system.color_tokens),
        design_system_hash=design_system.design_system_hash,
        manifest_hash=canonical_json_hash(payload),
    )


def export_frontend_design_system(
    *,
    design_system_path: Path = DEFAULT_FRONTEND_DESIGN_SYSTEM_PATH,
    manifest_path: Path = DEFAULT_FRONTEND_DESIGN_SYSTEM_MANIFEST_PATH,
    generated_at: datetime | None = None,
) -> FrontendDesignSystemBuildResultV1:
    design_system = build_frontend_design_system(generated_at=generated_at)
    validate_frontend_design_system(design_system=design_system)
    manifest = build_frontend_design_system_manifest(
        design_system=design_system,
        design_system_path=design_system_path,
        generated_at=generated_at,
    )

    design_system_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    design_system_path.write_text(
        json.dumps(design_system.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    manifest_path.write_text(
        json.dumps(manifest.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n",
        encoding="utf-8",
    )
    return FrontendDesignSystemBuildResultV1(design_system=design_system, manifest=manifest)
