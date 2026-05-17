#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agent_arena.verifier.public_bundle import verify_bundle


MIN_PY = (3, 12)


def _assert_python_version() -> None:
    if sys.version_info < MIN_PY:
        required = ".".join(str(v) for v in MIN_PY)
        found = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        raise SystemExit(
            f"Python {required}+ is required for public verifier reproducibility. "
            f"Detected Python {found}."
        )


def main() -> int:
    _assert_python_version()
    parser = argparse.ArgumentParser(description="Verify public verifier bundle")
    parser.add_argument("bundle_dir", type=Path)
    args = parser.parse_args()
    result = verify_bundle(args.bundle_dir)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
