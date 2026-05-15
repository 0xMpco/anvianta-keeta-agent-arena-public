from __future__ import annotations

import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_arena.keeta.sdk_bridge import run_keeta_bridge_dry_run


def main() -> int:
    result = run_keeta_bridge_dry_run()
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
