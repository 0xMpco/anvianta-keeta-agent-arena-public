from __future__ import annotations

import pytest

from scripts import external_agent_loop as loop
from scripts import openclaw_agent_loop as legacy_loop


def test_simulated_connector_decision_validation() -> None:
    context = {
        "round_id": "demo_round_0001",
        "market_id": "btc_5m_demo",
        "allowed_actions": ["BUY_YES", "BUY_NO", "HOLD"],
        "intelligence_context_summary": {"momentum_bias": "bullish"},
    }
    raw = loop._simulated_decision(
        context,
        agent_id="demo_external_agent",
        fallback_action="HOLD",
        fallback_confidence=0.7,
        profile="simulated",
        source="simulated",
    )
    validated = loop._validate_decision(
        raw,
        context=context,
        agent_id="demo_external_agent",
        profile="simulated",
        source="simulated",
    )
    assert validated["action"] == "BUY_YES"
    assert validated["metadata"]["source"] == "simulated"
    assert validated["metadata"]["profile"] == "simulated"


def test_command_connector_invalid_json_graceful_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Result:
        returncode = 0
        stdout = "not-json"
        stderr = ""

    monkeypatch.setattr(loop.shutil, "which", lambda _: "/usr/bin/fake")
    monkeypatch.setattr(loop.subprocess, "run", lambda *args, **kwargs: _Result())

    with pytest.raises(RuntimeError, match="valid JSON"):
        loop._command_decision('{\"hello\":\"world\"}', "fake-agent --json")


def test_health_timeout_retry_message(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    calls = {"n": 0}

    def _fake_request(base_url: str, method: str, path: str, body=None, *, timeout: float):
        calls["n"] += 1
        if calls["n"] == 1:
            raise TimeoutError("timed out")
        return {"status": "ok"}

    monkeypatch.setattr(loop, "_request", _fake_request)
    out = loop._health_check("https://anvianta-backend.onrender.com", timeout=90)
    captured = capsys.readouterr()
    assert out["status"] == "ok"
    assert "Backend may be waking up. Retrying once..." in captured.out
    assert calls["n"] == 2


def test_openclaw_wrapper_delegates_to_external_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    seen: dict[str, list[str]] = {"argv": []}

    def _fake_external_main() -> int:
        import sys

        seen["argv"] = list(sys.argv)
        return 0

    monkeypatch.setattr(legacy_loop, "external_main", _fake_external_main)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "openclaw_agent_loop.py",
            "--mode",
            "command",
            "--command",
            "openclaw run --json",
        ],
    )

    rc = legacy_loop.main()
    assert rc == 0
    assert "--profile" in seen["argv"]
    assert "openclaw" in seen["argv"]
