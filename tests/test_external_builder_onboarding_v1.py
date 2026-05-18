from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from agent_arena.identity.registry import PublicKeyRegistry
from agent_arena.identity.verification import verify_signed_decision_payload

ROOT = Path(__file__).resolve().parents[1]


def test_external_builder_agent_outputs_signed_decision(tmp_path: Path) -> None:
    out = tmp_path / "decision.json"
    done = subprocess.run(
        [
            sys.executable,
            str(ROOT / "examples" / "external_builder_agent.py"),
            "--context",
            str(ROOT / "tests" / "fixtures" / "market_context_fixture_v1.jsonl"),
            "--out",
            str(out),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_arena.agent_decision.v1"
    assert payload["action"] in {"LONG", "SHORT", "HOLD"}

    registry_path = out.with_name("decision_public_registry.json")
    registry = PublicKeyRegistry(registry_path)
    result = verify_signed_decision_payload(
        decision_payload=payload,
        registry=registry,
        allow_legacy_unsigned_demo_only=False,
    )
    assert result.verified is True
