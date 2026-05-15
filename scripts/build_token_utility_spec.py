from __future__ import annotations

import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent_arena.kernel.token_utility import (
    build_sample_stakes_preview,
    build_token_utility_spec,
    render_token_utility_report,
)


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "runtime" / "token"
OUT_SPEC = OUT_DIR / "token_utility_spec_v1.json"
OUT_STAKES = OUT_DIR / "sample_agent_stakes_v1.json"
OUT_REPORT = OUT_DIR / "token_utility_spec_report.md"


def main() -> int:
    spec = build_token_utility_spec()
    stakes = build_sample_stakes_preview()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_SPEC.write_text(json.dumps(spec.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    OUT_STAKES.write_text(json.dumps(stakes, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    OUT_REPORT.write_text(render_token_utility_report(spec, stakes), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "OK",
                "spec": str(OUT_SPEC),
                "stakes": str(OUT_STAKES),
                "report": str(OUT_REPORT),
                "token_status": spec.status,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

