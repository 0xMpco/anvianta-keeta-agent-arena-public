#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from agent_arena.identity.ed25519_keys import generate_ed25519_keypair
from agent_arena.identity.signing import sign_decision_payload


def load_context(context_path: Path) -> dict:
    if context_path.suffix == ".jsonl":
        rows = [json.loads(line) for line in context_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not rows:
            raise ValueError("Context fixture is empty.")
        return rows[-1]
    return json.loads(context_path.read_text(encoding="utf-8"))


def build_decision(context: dict, agent_id: str) -> dict:
    close_px = float(context.get("close", 0.0) or 0.0)
    open_px = float(context.get("open", close_px) or close_px)
    action = "LONG" if close_px >= open_px else "SHORT"
    payload = {
        "schema_version": "agent_arena.agent_decision.v1",
        "agent_id": agent_id,
        "context_id": context.get("context_id", "local_context_v1"),
        "action": action,
        "confidence": 0.61,
        "target_exposure": 0.15,
        "reasoning": "Demo bounded decision from visible candle context only.",
        "feature_refs_used": ["open", "close"],
        "created_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
    }
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="External builder demo agent (paper/demo only).")
    parser.add_argument("--context", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--agent-id", default="external_builder_agent_v1")
    args = parser.parse_args()

    context = load_context(args.context)
    keys = generate_ed25519_keypair()
    decision = build_decision(context, args.agent_id)
    decision.update(
        sign_decision_payload(
            decision_payload=decision,
            private_key_b64=keys["private_key"],
            public_key_id="pk-external-builder-v1",
        )
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(decision, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")

    registry_path = args.out.with_name(f"{args.out.stem}_public_registry.json")
    registry = {
        "schema_version": "agent_arena.public_key_registry.v1",
        "keys": [
            {
                "agent_id": args.agent_id,
                "public_key_id": "pk-external-builder-v1",
                "public_key": keys["public_key"],
                "created_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
                "status": "active",
            }
        ],
    }
    registry_path.write_text(json.dumps(registry, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": "PASS", "decision_path": str(args.out), "registry_path": str(registry_path)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
