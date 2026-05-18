#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

from agent_arena.verifier.public_bundle import verify_bundle


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify public verifier bundle")
    parser.add_argument("bundle_dir", type=Path, nargs="?", default=Path("artifacts/public_verifier_bundle"))
    args = parser.parse_args()
    result = verify_bundle(args.bundle_dir)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
