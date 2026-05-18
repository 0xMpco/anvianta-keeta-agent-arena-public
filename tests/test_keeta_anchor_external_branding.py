"""External-facing ANVIANTA branding guard for Keeta anchor artifacts.

The internal Python package / repo folder may stay ``agent_arena``, but any
schema name, field, or document that the Keeta team or an external reviewer
sees must clearly say ANVIANTA. These tests fail loudly if the legacy
``agent_arena.keeta_anchor_*`` schema names creep back into the
reviewer-facing TypeScript bridge sources.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BRIDGE_SRC = REPO_ROOT / "keeta_bridge" / "src"


def _read(name: str) -> str:
    return (BRIDGE_SRC / name).read_text(encoding="utf-8")


def test_receipt_bridge_uses_anvianta_schema() -> None:
    src = _read("verify_anchor_payload_receipt.ts")
    assert '"anvianta.keeta_anchor_receipt.v1"' in src
    assert "agent_arena.keeta_anchor_receipt.v1" not in src
    assert '"ANVIANTA Proof Bundle Anchor Pipeline"' in src


def test_submit_bridge_uses_anvianta_schema() -> None:
    src = _read("submit_anchor_payload.ts")
    assert '"anvianta.keeta_anchor_submit.v1"' in src
    assert "agent_arena.keeta_anchor_submit.v1" not in src
    assert 'brand: "ANVIANTA"' in src


def test_receipt_bridge_has_no_seed_leakage_surface() -> None:
    src = _read("verify_anchor_payload_receipt.ts")
    lowered = src.lower()
    # The read-only verifier must never read or require a seed/secret.
    assert "fromseed" not in lowered
    assert "anvianta_keeta_seed" not in lowered
    assert "process.env.anvianta_keeta_seed" not in lowered


def test_receipt_bridge_is_read_only() -> None:
    src = _read("verify_anchor_payload_receipt.ts")
    # No mutating SDK calls in the read-only verifier.
    assert ".setInfo(" not in src
    assert ".recover(" not in src
    assert ".send(" not in src
