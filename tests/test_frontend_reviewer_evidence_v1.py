from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FRONTEND_EVIDENCE_FILES = [
    ROOT / "frontend" / "src" / "components" / "AgentDecisionContextCards.jsx",
    ROOT / "frontend" / "src" / "components" / "ReviewerEvidenceCards.jsx",
    ROOT / "frontend" / "src" / "components" / "Hero.jsx",
    ROOT / "frontend" / "src" / "pages" / "ProofPage.jsx",
    ROOT / "frontend" / "src" / "pages" / "ArenaPage.jsx",
    ROOT / "frontend" / "src" / "pages" / "BuildersPage.jsx",
    ROOT / "frontend" / "src" / "data" / "reviewerEvidence.js",
]

FORBIDDEN_CLAIMS = [
    "explorer-confirmed",
    "mainnet-ready",
    "production settlement",
    "immutable blockchain proof",
    "trustless",
    "decentralized verification",
    "guaranteed performance",
    "investment performance verification",
]


def test_frontend_reviewer_evidence_copy_is_conservative() -> None:
    combined = "\n".join(path.read_text(encoding="utf-8") for path in FRONTEND_EVIDENCE_FILES)
    lowered = combined.lower()
    assert "SDK-state payload-hash confirmed on Keeta testnet".lower() in lowered
    assert "Explorer confirmation pending".lower() in lowered
    assert "Release trust gate PASS".lower() in lowered
    assert "Reviewer evidence pack PASS".lower() in lowered
    assert "What the agent saw".lower() in lowered
    assert "No-lookahead boundary".lower() in lowered
    assert "Technical state".lower() in lowered
    assert "Risk flags".lower() in lowered
    assert "Allowed actions".lower() in lowered
    for claim in FORBIDDEN_CLAIMS:
        assert claim not in lowered
