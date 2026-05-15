from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from agent_arena.kernel.dashboard_export import build_dashboard_state
from agent_arena.keeta.sdk_bridge import run_keeta_bridge_dry_run
from agent_arena.kernel.manifest_chain import validate_manifest_chain
from agent_arena.sdk.client import ArenaClient
from agent_arena.storage.jsonl_store import read_jsonl


ROOT = Path(__file__).resolve().parents[2]
DECISIONS_PATH = ROOT / "runtime" / "decisions" / "decisions_v1.jsonl"
LEADERBOARD_PATH = ROOT / "runtime" / "leaderboard" / "leaderboard_v1.json"
MANIFEST_PATH = ROOT / "runtime" / "arena_rounds" / "round_manifest_v1.json"
CHAIN_PATH = ROOT / "runtime" / "arena_rounds" / "manifest_chain_v1.jsonl"
DASHBOARD_PATH = ROOT / "runtime" / "dashboard" / "dashboard_state_v1.json"
AGENTS_PATH = ROOT / "runtime" / "agents" / "agents_v1.json"
ROUND_RESULT_PATH = ROOT / "runtime" / "paper_ledger" / "paper_round_result_v1.json"
CHAIN_VALIDATION_PATH = ROOT / "runtime" / "arena_rounds" / "manifest_chain_validation_v1.json"
SDK_DEMO_PATH = ROOT / "runtime" / "sdk_demo" / "sdk_demo_result_v1.json"
REPLAY_WINDOW_PATH = ROOT / "runtime" / "contexts" / "replay_window_v1.jsonl"
REPLAY_METADATA_PATH = ROOT / "runtime" / "contexts" / "replay_window_metadata_v1.json"
REPLAY_DECISIONS_PATH = ROOT / "runtime" / "decisions" / "replay_decisions_v1.jsonl"
REPLAY_RUNS_DIR = ROOT / "runtime" / "replay_runs"
KEETA_ANCHOR_PATH = ROOT / "runtime" / "keeta" / "keeta_anchor_event_v1.json"
TOKEN_SPEC_PATH = ROOT / "runtime" / "token" / "token_utility_spec_v1.json"
TOKEN_STAKES_PATH = ROOT / "runtime" / "token" / "sample_agent_stakes_v1.json"
TOURNAMENT_PREVIEW_PATH = ROOT / "runtime" / "tournaments" / "tournament_preview_v1.json"
REPUTATION_PROFILES_PATH = ROOT / "runtime" / "reputation" / "agent_reputation_profiles_v1.json"
FULL_DEMO_RESULT_PATH = ROOT / "runtime" / "demo" / "full_demo_result_v1.json"
KEETA_BRIDGE_DRY_RUN_PATH = ROOT / "runtime" / "keeta" / "keeta_bridge_dry_run_v1.json"

router = APIRouter()


def _client() -> ArenaClient:
    return ArenaClient()


def _run_module(module: str) -> dict[str, Any]:
    done = subprocess.run(
        ["python3", "-m", module],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        return json.loads(done.stdout.strip() or "{}")
    except json.JSONDecodeError:
        return {"status": "OK", "raw_stdout": done.stdout.strip()}


@router.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "mode": "local_only", "arena_mode": "SIGNAL_ARENA_V1"}


@router.get("/contexts/latest")
def get_latest_context() -> dict[str, Any]:
    context = _client().get_latest_context()
    return context.model_dump(mode="json")


@router.get("/contexts/{context_id}")
def get_context_by_id(context_id: str) -> dict[str, Any]:
    try:
        context = _client().get_context_by_id(context_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return context.model_dump(mode="json")


@router.get("/agents")
def get_agents() -> dict[str, Any]:
    agents = [a.model_dump(mode="json") for a in _client().list_agents()]
    return {"count": len(agents), "agents": agents}


@router.get("/agents/{agent_id}")
def get_agent(agent_id: str) -> dict[str, Any]:
    for agent in _client().list_agents():
        if agent.agent_id == agent_id:
            return agent.model_dump(mode="json")
    raise HTTPException(status_code=404, detail=f"Unknown agent_id: {agent_id}")


@router.post("/decisions")
def post_decision(payload: dict[str, Any]) -> dict[str, Any]:
    result = _client().submit_decision(payload)
    if result.get("status") == "REJECTED":
        raise HTTPException(status_code=400, detail=result.get("error", "Decision rejected"))
    return {
        "status": result["status"],
        "payload_hash": result.get("decision_hash"),
        "decision": result.get("decision"),
    }


@router.get("/decisions/latest")
def get_latest_decision() -> dict[str, Any]:
    rows = read_jsonl(DECISIONS_PATH)
    if not rows:
        raise HTTPException(status_code=404, detail="No decisions available.")
    return rows[-1]


@router.post("/arena/run-round")
def run_round() -> dict[str, Any]:
    return _run_module("scripts.run_paper_round")


@router.get("/leaderboard")
def get_leaderboard() -> dict[str, Any]:
    if not LEADERBOARD_PATH.exists():
        raise HTTPException(status_code=404, detail="Leaderboard artifact not found.")
    return json.loads(LEADERBOARD_PATH.read_text(encoding="utf-8"))


@router.post("/arena/build-leaderboard")
def build_leaderboard() -> dict[str, Any]:
    return _run_module("scripts.build_leaderboard")


@router.post("/arena/build-manifest")
def build_manifest() -> dict[str, Any]:
    return _run_module("scripts.build_round_manifest")


@router.get("/manifest/latest")
def get_latest_manifest() -> dict[str, Any]:
    if not MANIFEST_PATH.exists():
        raise HTTPException(status_code=404, detail="Manifest artifact not found.")
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


@router.get("/manifest-chain/validate")
def get_manifest_chain_validation() -> dict[str, Any]:
    return validate_manifest_chain(CHAIN_PATH)


@router.post("/demo/run-sdk-demo")
def run_sdk_demo() -> dict[str, Any]:
    return _run_module("scripts.run_sdk_demo")


@router.post("/demo/run-full-demo")
def post_run_full_demo(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    cmd = ["python3", "-m", "scripts.run_full_demo"]
    if "rows" in payload:
        cmd += ["--rows", str(int(payload["rows"]))]
    if "decision_rows" in payload:
        cmd += ["--decision-rows", str(int(payload["decision_rows"]))]
    if "start_index" in payload:
        cmd += ["--start-index", str(int(payload["start_index"]))]
    if "symbol" in payload:
        cmd += ["--symbol", str(payload["symbol"])]
    done = subprocess.run(cmd, cwd=str(ROOT), check=True, capture_output=True, text=True)
    return json.loads(done.stdout.strip() or "{}")


@router.get("/demo/full-demo-result/latest")
def get_full_demo_result_latest() -> dict[str, Any]:
    if not FULL_DEMO_RESULT_PATH.exists():
        raise HTTPException(status_code=404, detail="Full demo result not found. Run full demo first.")
    return json.loads(FULL_DEMO_RESULT_PATH.read_text(encoding="utf-8"))


@router.get("/dashboard/state")
def get_dashboard_state() -> dict[str, Any]:
    if DASHBOARD_PATH.exists():
        cached = json.loads(DASHBOARD_PATH.read_text(encoding="utf-8"))
        if (
            "keeta_anchor_preview" in cached
            and cached["keeta_anchor_preview"].get("tx_status") is not None
            and cached["keeta_anchor_preview"].get("bridge_status") is not None
            and "tournament_preview" in cached
            and "reputation_preview" in cached
        ):
            return cached
    if not CHAIN_VALIDATION_PATH.exists():
        _run_module("scripts.validate_manifest_chain")
    state = build_dashboard_state(
        agents_path=AGENTS_PATH,
        leaderboard_path=LEADERBOARD_PATH,
        decisions_path=DECISIONS_PATH,
        paper_round_result_path=ROUND_RESULT_PATH,
        round_manifest_path=MANIFEST_PATH,
        manifest_chain_validation_path=CHAIN_VALIDATION_PATH,
        sdk_demo_result_path=SDK_DEMO_PATH if SDK_DEMO_PATH.exists() else None,
        replay_window_metadata_path=REPLAY_METADATA_PATH if REPLAY_METADATA_PATH.exists() else None,
        replay_decisions_path=REPLAY_DECISIONS_PATH if REPLAY_DECISIONS_PATH.exists() else None,
        replay_orders_path=(REPLAY_RUNS_DIR / "orders_replay_v1.jsonl"),
        replay_fills_path=(REPLAY_RUNS_DIR / "fills_replay_v1.jsonl"),
        replay_leaderboard_path=(REPLAY_RUNS_DIR / "replay_leaderboard_v1.json"),
        replay_round_result_path=(REPLAY_RUNS_DIR / "replay_round_result_v1.json"),
        keeta_anchor_event_path=KEETA_ANCHOR_PATH if KEETA_ANCHOR_PATH.exists() else None,
        keeta_bridge_dry_run_path=KEETA_BRIDGE_DRY_RUN_PATH if KEETA_BRIDGE_DRY_RUN_PATH.exists() else None,
        token_utility_spec_path=TOKEN_SPEC_PATH if TOKEN_SPEC_PATH.exists() else None,
        token_stakes_preview_path=TOKEN_STAKES_PATH if TOKEN_STAKES_PATH.exists() else None,
        tournament_preview_path=TOURNAMENT_PREVIEW_PATH if TOURNAMENT_PREVIEW_PATH.exists() else None,
        reputation_profiles_path=REPUTATION_PROFILES_PATH if REPUTATION_PROFILES_PATH.exists() else None,
    )
    DASHBOARD_PATH.parent.mkdir(parents=True, exist_ok=True)
    DASHBOARD_PATH.write_text(json.dumps(state.model_dump(mode="json"), indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return state.model_dump(mode="json")


@router.get("/replay-window/latest")
def get_replay_window_latest() -> dict[str, Any]:
    if not REPLAY_METADATA_PATH.exists():
        raise HTTPException(status_code=404, detail="Replay window metadata not found. Build replay window first.")
    metadata = json.loads(REPLAY_METADATA_PATH.read_text(encoding="utf-8"))
    rows = read_jsonl(REPLAY_WINDOW_PATH)
    return {"metadata": metadata, "row_count": len(rows)}


@router.post("/replay-window/build")
def post_replay_window_build(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    cmd = [
        "python3",
        "-m",
        "scripts.build_replay_window",
        "--rows",
        str(int(payload.get("rows", 100))),
        "--start-index",
        str(int(payload.get("start_index", 0))),
        "--symbol",
        str(payload.get("symbol", "BTCUSDT")),
    ]
    done = subprocess.run(cmd, cwd=str(ROOT), check=True, capture_output=True, text=True)
    return json.loads(done.stdout.strip() or "{}")


@router.post("/replay/submit-sample-decisions")
def post_replay_submit_sample_decisions(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    rows = int(payload.get("rows", 20))
    done = subprocess.run(
        ["python3", "-m", "scripts.submit_replay_sample_decisions", "--rows", str(rows)],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(done.stdout.strip() or "{}")


@router.post("/replay/run-round")
def post_replay_run_round() -> dict[str, Any]:
    done = subprocess.run(
        ["python3", "-m", "scripts.run_paper_round", "--context-source", "replay"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(done.stdout.strip() or "{}")


@router.post("/replay/build-leaderboard")
def post_replay_build_leaderboard() -> dict[str, Any]:
    done = subprocess.run(
        ["python3", "-m", "scripts.build_leaderboard", "--mode", "replay"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(done.stdout.strip() or "{}")


@router.get("/replay/summary")
def get_replay_summary() -> dict[str, Any]:
    replay_meta = json.loads(REPLAY_METADATA_PATH.read_text(encoding="utf-8")) if REPLAY_METADATA_PATH.exists() else {}
    replay_decisions = len(read_jsonl(REPLAY_DECISIONS_PATH))
    orders_path = REPLAY_RUNS_DIR / "orders_replay_v1.jsonl"
    fills_path = REPLAY_RUNS_DIR / "fills_replay_v1.jsonl"
    snaps_path = REPLAY_RUNS_DIR / "account_snapshots_replay_v1.jsonl"
    result_path = REPLAY_RUNS_DIR / "replay_round_result_v1.json"
    leaderboard_path = REPLAY_RUNS_DIR / "replay_leaderboard_v1.json"
    result = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {}
    lb = json.loads(leaderboard_path.read_text(encoding="utf-8")) if leaderboard_path.exists() else {}
    return {
        "status": "OK",
        "replay_rows": replay_meta.get("row_count_written", 0),
        "replay_decisions": replay_decisions,
        "replay_orders": len(read_jsonl(orders_path)),
        "replay_fills": len(read_jsonl(fills_path)),
        "replay_snapshots": len(read_jsonl(snaps_path)),
        "replay_leaderboard_rows": len(lb.get("rows", [])) if lb else 0,
        "replay_round_id": result.get("round_id"),
        "replay_first_ts": replay_meta.get("first_base_ts"),
        "replay_last_ts": replay_meta.get("last_base_ts"),
    }


@router.post("/keeta/build-anchor-event")
def post_keeta_build_anchor_event(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = payload or {}
    cmd = ["python3", "-m", "scripts.build_keeta_anchor_event"]
    if "environment" in payload:
        cmd += ["--environment", str(payload["environment"])]
    if "anchor_type" in payload:
        cmd += ["--anchor-type", str(payload["anchor_type"])]
    done = subprocess.run(cmd, cwd=str(ROOT), check=True, capture_output=True, text=True)
    return json.loads(done.stdout.strip() or "{}")


@router.get("/keeta/anchor-event/latest")
def get_keeta_anchor_event_latest() -> dict[str, Any]:
    if not KEETA_ANCHOR_PATH.exists():
        raise HTTPException(status_code=404, detail="Keeta anchor event not found. Build anchor event first.")
    return json.loads(KEETA_ANCHOR_PATH.read_text(encoding="utf-8"))


@router.post("/keeta/bridge/dry-run")
def post_keeta_bridge_dry_run() -> dict[str, Any]:
    try:
        return run_keeta_bridge_dry_run()
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/keeta/bridge/dry-run/latest")
def get_keeta_bridge_dry_run_latest() -> dict[str, Any]:
    if not KEETA_BRIDGE_DRY_RUN_PATH.exists():
        raise HTTPException(status_code=404, detail="Keeta bridge dry-run artifact not found. Run dry-run first.")
    return json.loads(KEETA_BRIDGE_DRY_RUN_PATH.read_text(encoding="utf-8"))


@router.post("/token/build-utility-spec")
def post_token_build_utility_spec() -> dict[str, Any]:
    done = subprocess.run(
        ["python3", "-m", "scripts.build_token_utility_spec"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(done.stdout.strip() or "{}")


@router.get("/token/utility-spec/latest")
def get_token_utility_spec_latest() -> dict[str, Any]:
    if not TOKEN_SPEC_PATH.exists():
        raise HTTPException(status_code=404, detail="Token utility spec not found. Build spec first.")
    return json.loads(TOKEN_SPEC_PATH.read_text(encoding="utf-8"))


@router.get("/token/stakes/preview")
def get_token_stakes_preview() -> dict[str, Any]:
    if not TOKEN_STAKES_PATH.exists():
        raise HTTPException(status_code=404, detail="Token stakes preview not found. Build token spec first.")
    return json.loads(TOKEN_STAKES_PATH.read_text(encoding="utf-8"))


@router.post("/tournaments/build-preview")
def post_tournaments_build_preview() -> dict[str, Any]:
    done = subprocess.run(
        ["python3", "-m", "scripts.build_tournament_preview"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(done.stdout.strip() or "{}")


@router.get("/tournaments/preview/latest")
def get_tournaments_preview_latest() -> dict[str, Any]:
    if not TOURNAMENT_PREVIEW_PATH.exists():
        raise HTTPException(status_code=404, detail="Tournament preview not found. Build preview first.")
    return json.loads(TOURNAMENT_PREVIEW_PATH.read_text(encoding="utf-8"))


@router.post("/reputation/build-profiles")
def post_reputation_build_profiles() -> dict[str, Any]:
    done = subprocess.run(
        ["python3", "-m", "scripts.build_reputation_profiles"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(done.stdout.strip() or "{}")


@router.get("/reputation/profiles/latest")
def get_reputation_profiles_latest() -> dict[str, Any]:
    if not REPUTATION_PROFILES_PATH.exists():
        raise HTTPException(status_code=404, detail="Reputation profiles not found. Build profiles first.")
    return json.loads(REPUTATION_PROFILES_PATH.read_text(encoding="utf-8"))


@router.get("/reputation/agents/{agent_id}")
def get_reputation_agent(agent_id: str) -> dict[str, Any]:
    if not REPUTATION_PROFILES_PATH.exists():
        raise HTTPException(status_code=404, detail="Reputation profiles not found. Build profiles first.")
    payload = json.loads(REPUTATION_PROFILES_PATH.read_text(encoding="utf-8"))
    for row in payload.get("profiles", []):
        if row.get("agent_id") == agent_id:
            return row
    raise HTTPException(status_code=404, detail=f"Unknown agent_id in reputation profiles: {agent_id}")
