from __future__ import annotations

import json
from pathlib import Path

from agent_arena.external_verifier_sdk import summarize_verification_result, verify_public_bundle


def main() -> int:
    bundle_dir = Path("artifacts/public_verifier_bundle")
    result = verify_public_bundle(bundle_dir)
    print(json.dumps(summarize_verification_result(result), indent=2, ensure_ascii=True, sort_keys=True))
    return 0 if result.get("status") == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
