from __future__ import annotations

import builtins
import json
import os
import socket
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Protocol, runtime_checkable

from agent_arena.contracts.external_prediction_agent_adapter_v1 import (
    ExternalPredictionAgentContext,
    ExternalPredictionAgentDecision,
    ExternalPredictionAgentMetadata,
    ExternalPredictionAgentResult,
)
from agent_arena.kernel.artifact_hashing import canonical_json_hash
from agent_arena.prediction_market.tournament_engine import ROUNDS_PATH, build_prediction_tournament_demo


ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = ROOT / "artifacts" / "prediction_market" / "external_agents"

DEMO_RESULTS_PATH = ARTIFACT_DIR / "external_agent_demo_results.json"
REGISTRY_PATH = ARTIFACT_DIR / "external_agent_registry.json"
VALIDATION_PATH = ARTIFACT_DIR / "external_agent_validation.json"


@runtime_checkable
class ExternalPredictionAgentAdapter(Protocol):
    def get_agent_metadata(self) -> ExternalPredictionAgentMetadata:
        ...

    def predict(self, context: ExternalPredictionAgentContext) -> ExternalPredictionAgentResult:
        ...


def _stable_ratio(seed: str) -> float:
    payload = canonical_json_hash({"seed": seed})
    # hash looks like sha256:...
    frac = int(payload.split(":", 1)[1][:8], 16) / float(0xFFFFFFFF)
    return round(min(max(frac, 0.0), 1.0), 6)


def _decision_from_prediction(prediction: str, confidence: float, reasoning: str | None) -> ExternalPredictionAgentDecision:
    return ExternalPredictionAgentDecision(
        prediction=prediction,
        confidence=confidence,
        reasoning_summary=reasoning,
    )


class RandomAgentAdapter:
    def get_agent_metadata(self) -> ExternalPredictionAgentMetadata:
        return ExternalPredictionAgentMetadata(
            adapter_id="external_random_agent_adapter",
            agent_id="external_random_agent",
            display_name="External Random Agent",
            adapter_version="v1",
            deterministic_local_only=True,
            stateless_interface=True,
            network_access_required=False,
            description="Deterministic pseudo-random local baseline adapter.",
        )

    def predict(self, context: ExternalPredictionAgentContext) -> ExternalPredictionAgentResult:
        ratio = _stable_ratio(f"{context.context_id}:random")
        if ratio < 0.18:
            prediction = "ABSTAIN"
            confidence = 0.0
            reason = "Low deterministic edge; abstaining."
        elif ratio >= 0.5:
            prediction = "PREDICT_YES"
            confidence = round(0.5 + ratio * 0.45, 6)
            reason = "Deterministic pseudo-random policy selected YES."
        else:
            prediction = "PREDICT_NO"
            confidence = round(0.5 + (1.0 - ratio) * 0.45, 6)
            reason = "Deterministic pseudo-random policy selected NO."

        decision = _decision_from_prediction(prediction, confidence, reason)
        meta = self.get_agent_metadata()
        return ExternalPredictionAgentResult(
            adapter_id=meta.adapter_id,
            agent_id=meta.agent_id,
            context_id=context.context_id,
            decision=decision,
            predicted_at=context.deterministic_decision_time,
            deterministic_timestamp=True,
        )


class MomentumAgentAdapter:
    def get_agent_metadata(self) -> ExternalPredictionAgentMetadata:
        return ExternalPredictionAgentMetadata(
            adapter_id="external_momentum_agent_adapter",
            agent_id="external_momentum_agent",
            display_name="External Momentum Agent",
            adapter_version="v1",
            deterministic_local_only=True,
            stateless_interface=True,
            network_access_required=False,
            description="Direction-following deterministic local momentum adapter.",
        )

    def predict(self, context: ExternalPredictionAgentContext) -> ExternalPredictionAgentResult:
        up_signal = "_UP_" in context.market_id
        prediction = "PREDICT_YES" if up_signal else "PREDICT_NO"
        confidence = 0.74 if up_signal else 0.71
        decision = _decision_from_prediction(prediction, confidence, "Momentum signal follows market direction token.")
        meta = self.get_agent_metadata()
        return ExternalPredictionAgentResult(
            adapter_id=meta.adapter_id,
            agent_id=meta.agent_id,
            context_id=context.context_id,
            decision=decision,
            predicted_at=context.deterministic_decision_time,
            deterministic_timestamp=True,
        )


class ContrarianAgentAdapter:
    def get_agent_metadata(self) -> ExternalPredictionAgentMetadata:
        return ExternalPredictionAgentMetadata(
            adapter_id="external_contrarian_agent_adapter",
            agent_id="external_contrarian_agent",
            display_name="External Contrarian Agent",
            adapter_version="v1",
            deterministic_local_only=True,
            stateless_interface=True,
            network_access_required=False,
            description="Direction-fading deterministic local contrarian adapter.",
        )

    def predict(self, context: ExternalPredictionAgentContext) -> ExternalPredictionAgentResult:
        up_signal = "_UP_" in context.market_id
        prediction = "PREDICT_NO" if up_signal else "PREDICT_YES"
        confidence = 0.69 if up_signal else 0.67
        decision = _decision_from_prediction(prediction, confidence, "Contrarian signal fades market direction token.")
        meta = self.get_agent_metadata()
        return ExternalPredictionAgentResult(
            adapter_id=meta.adapter_id,
            agent_id=meta.agent_id,
            context_id=context.context_id,
            decision=decision,
            predicted_at=context.deterministic_decision_time,
            deterministic_timestamp=True,
        )


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def _load_round_contexts() -> list[ExternalPredictionAgentContext]:
    build_prediction_tournament_demo()
    rounds_payload = json.loads(ROUNDS_PATH.read_text(encoding="utf-8"))
    rounds = rounds_payload["rounds"]
    contexts: list[ExternalPredictionAgentContext] = []
    for round_row in rounds:
        start_time = datetime.fromisoformat(str(round_row["start_time"]).replace("Z", "+00:00"))
        for index, market_id in enumerate(round_row["markets"], start=1):
            decision_time = start_time + timedelta(minutes=index)
            contexts.append(
                ExternalPredictionAgentContext(
                    context_id=f"{round_row['round_id']}:{market_id}",
                    tournament_id=round_row["tournament_id"],
                    season_id=round_row["season_id"],
                    round_id=round_row["round_id"],
                    round_number=int(round_row["round_number"]),
                    market_id=market_id,
                    market_question=f"Will {market_id} resolve YES?",
                    deterministic_decision_time=decision_time,
                )
            )
    return contexts


def build_external_prediction_agent_registry() -> list[ExternalPredictionAgentAdapter]:
    return [
        RandomAgentAdapter(),
        MomentumAgentAdapter(),
        ContrarianAgentAdapter(),
    ]


def _validate_metadata(metadata: ExternalPredictionAgentMetadata) -> None:
    if not metadata.deterministic_local_only:
        raise ValueError("Adapter metadata must declare deterministic_local_only=True")
    if not metadata.stateless_interface:
        raise ValueError("Adapter metadata must declare stateless_interface=True")
    if metadata.network_access_required:
        raise ValueError("Adapter metadata must declare network_access_required=False")


@contextmanager
def _block_network_calls():
    original_create_connection = socket.create_connection
    original_socket_connect = socket.socket.connect

    def _blocked_create_connection(*args, **kwargs):  # noqa: ANN001, ANN002
        raise RuntimeError("Network access is blocked for external prediction adapters")

    def _blocked_socket_connect(self, *args, **kwargs):  # noqa: ANN001, ANN002
        raise RuntimeError("Network access is blocked for external prediction adapters")

    socket.create_connection = _blocked_create_connection
    socket.socket.connect = _blocked_socket_connect
    try:
        yield
    finally:
        socket.create_connection = original_create_connection
        socket.socket.connect = original_socket_connect


@contextmanager
def _enforce_write_scope(allowed_root: Path):
    original_builtin_open = builtins.open
    original_path_open = Path.open
    original_os_open = os.open

    def _in_allowed(path_obj: Path) -> bool:
        try:
            path_obj.resolve().relative_to(allowed_root.resolve())
            return True
        except ValueError:
            return False

    def _is_write_mode(mode: str) -> bool:
        return any(flag in mode for flag in ("w", "a", "x", "+"))

    def _guard_path(path: str | os.PathLike[str], mode: str) -> None:
        if not _is_write_mode(mode):
            return
        path_obj = Path(path)
        if not _in_allowed(path_obj):
            raise PermissionError(f"Adapter attempted file mutation outside artifacts: {path_obj}")

    def _guard_flags(path: str | os.PathLike[str], flags: int) -> None:
        write_flags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
        if not (flags & write_flags):
            return
        path_obj = Path(path)
        if not _in_allowed(path_obj):
            raise PermissionError(f"Adapter attempted os.open mutation outside artifacts: {path_obj}")

    def _safe_builtin_open(file, mode="r", *args, **kwargs):  # noqa: ANN001
        if isinstance(file, (str, os.PathLike)):
            _guard_path(file, mode)
        return original_builtin_open(file, mode, *args, **kwargs)

    def _safe_path_open(self, mode="r", buffering=-1, encoding=None, errors=None, newline=None):
        _guard_path(self, mode)
        return original_path_open(self, mode, buffering, encoding, errors, newline)

    def _safe_os_open(path, flags, mode=0o777, *, dir_fd=None):  # noqa: ANN001
        if isinstance(path, (str, os.PathLike)):
            _guard_flags(path, flags)
        return original_os_open(path, flags, mode, dir_fd=dir_fd)

    builtins.open = _safe_builtin_open
    Path.open = _safe_path_open
    os.open = _safe_os_open
    try:
        yield
    finally:
        builtins.open = original_builtin_open
        Path.open = original_path_open
        os.open = original_os_open


def validate_external_prediction_adapter(
    adapter: ExternalPredictionAgentAdapter,
    contexts: list[ExternalPredictionAgentContext],
) -> dict:
    metadata = adapter.get_agent_metadata()
    _validate_metadata(metadata)

    deterministic_checks: list[dict] = []

    for context in contexts:
        with _block_network_calls(), _enforce_write_scope(ROOT / "artifacts"):
            raw_result_a = adapter.predict(context)
            raw_result_b = adapter.predict(context)

        # Explicit schema and deterministic checks.
        result_a = ExternalPredictionAgentResult.model_validate(
            raw_result_a.model_dump(mode="json") if isinstance(raw_result_a, ExternalPredictionAgentResult) else raw_result_a
        )
        result_b = ExternalPredictionAgentResult.model_validate(
            raw_result_b.model_dump(mode="json") if isinstance(raw_result_b, ExternalPredictionAgentResult) else raw_result_b
        )

        if result_a.model_dump(mode="json") != result_b.model_dump(mode="json"):
            raise ValueError(
                f"Adapter returned non-deterministic output for context_id={context.context_id} "
                f"adapter_id={metadata.adapter_id}"
            )
        if result_a.context_id != context.context_id:
            raise ValueError(f"Adapter context_id mismatch for adapter_id={metadata.adapter_id}")
        if result_a.agent_id != metadata.agent_id:
            raise ValueError(f"Adapter agent_id mismatch for adapter_id={metadata.adapter_id}")
        if result_a.adapter_id != metadata.adapter_id:
            raise ValueError(f"Adapter adapter_id mismatch for adapter_id={metadata.adapter_id}")
        if result_a.predicted_at != context.deterministic_decision_time:
            raise ValueError(f"Adapter predicted_at must equal deterministic_decision_time for adapter_id={metadata.adapter_id}")
        if not result_a.deterministic_timestamp:
            raise ValueError(f"Adapter must set deterministic_timestamp=True for adapter_id={metadata.adapter_id}")

        pred = result_a.decision.prediction
        if pred not in {"PREDICT_YES", "PREDICT_NO", "ABSTAIN"}:
            raise ValueError(f"Unsupported prediction '{pred}' from adapter_id={metadata.adapter_id}")
        conf = float(result_a.decision.confidence)
        if conf < 0 or conf > 1:
            raise ValueError(f"Confidence out of bounds for adapter_id={metadata.adapter_id}: {conf}")

        deterministic_checks.append(
            {
                "context_id": context.context_id,
                "prediction": pred,
                "confidence": conf,
            }
        )

    return {
        "adapter_id": metadata.adapter_id,
        "agent_id": metadata.agent_id,
        "status": "OK",
        "validated_context_count": len(contexts),
        "deterministic": True,
        "checks": deterministic_checks,
    }


def run_external_prediction_agent_demo() -> dict:
    contexts = _load_round_contexts()
    adapters = build_external_prediction_agent_registry()

    validation_results: list[dict] = []
    registry_entries: list[dict] = []
    demo_results: list[dict] = []

    for adapter in adapters:
        metadata = adapter.get_agent_metadata()
        _validate_metadata(metadata)
        registry_entries.append(metadata.model_dump(mode="json"))

        adapter_validation = validate_external_prediction_adapter(adapter, contexts)
        validation_results.append(adapter_validation)

        for context in contexts:
            with _block_network_calls(), _enforce_write_scope(ROOT / "artifacts"):
                result = adapter.predict(context)
            demo_results.append(result.model_dump(mode="json"))

    registry_payload = {
        "schema_version": "agent_arena.external_prediction_agent_registry.v1",
        "module": "prediction_market",
        "adapter_count": len(registry_entries),
        "adapters": sorted(registry_entries, key=lambda row: row["adapter_id"]),
        "safety": {
            "local_deterministic_execution_only": True,
            "no_network_calls": True,
            "no_keeta_changes": True,
            "no_live_trading": True,
            "no_external_api_calls": True,
        },
    }

    validation_payload = {
        "schema_version": "agent_arena.external_prediction_agent_validation.v1",
        "module": "prediction_market",
        "validated_adapter_count": len(validation_results),
        "results": sorted(validation_results, key=lambda row: row["adapter_id"]),
    }

    # Stable ordering for deterministic artifact bytes.
    sorted_contexts = sorted((row.model_dump(mode="json") for row in contexts), key=lambda row: row["context_id"])
    sorted_demo_results = sorted(
        demo_results,
        key=lambda row: (row["adapter_id"], row["context_id"]),
    )

    results_payload = {
        "schema_version": "agent_arena.external_prediction_agent_demo_results.v1",
        "module": "prediction_market",
        "context_count": len(sorted_contexts),
        "adapter_count": len(adapters),
        "contexts": sorted_contexts,
        "results": sorted_demo_results,
        "summary": {
            "prediction_counts": {
                "PREDICT_YES": sum(1 for row in sorted_demo_results if row["decision"]["prediction"] == "PREDICT_YES"),
                "PREDICT_NO": sum(1 for row in sorted_demo_results if row["decision"]["prediction"] == "PREDICT_NO"),
                "ABSTAIN": sum(1 for row in sorted_demo_results if row["decision"]["prediction"] == "ABSTAIN"),
            },
            "deterministic": True,
        },
    }

    _write_json(REGISTRY_PATH, registry_payload)
    _write_json(VALIDATION_PATH, validation_payload)
    _write_json(DEMO_RESULTS_PATH, results_payload)

    return {
        "schema_version": "agent_arena.external_prediction_agent_demo_run.v1",
        "registry": registry_payload,
        "validation": validation_payload,
        "results": results_payload,
        "paths": {
            "demo_results_path": str(DEMO_RESULTS_PATH),
            "registry_path": str(REGISTRY_PATH),
            "validation_path": str(VALIDATION_PATH),
        },
    }
