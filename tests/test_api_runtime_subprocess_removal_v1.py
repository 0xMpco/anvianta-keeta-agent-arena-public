from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import create_app


def test_full_demo_route_does_not_accept_user_module(monkeypatch) -> None:
    called: dict[str, object] = {}

    def _fake_runner(*, repo_root, module, args=None, timeout_seconds=25):
        called["module"] = module
        called["args"] = list(args or [])

        class _Result:
            ok = True
            parsed_json = {"status": "OK"}
            stdout = ""
            stderr = ""
            returncode = 0
            error = None
            __dict__ = {
                "ok": True,
                "module": module,
                "returncode": 0,
                "parsed_json": {"status": "OK"},
                "stdout": "",
                "stderr": "",
                "error": None,
            }

        return _Result()

    import agent_arena.api.routes as routes

    monkeypatch.setattr(routes, "run_internal_demo_script_only", _fake_runner)
    client = TestClient(create_app())
    response = client.post("/demo/run-full-demo", json={"module": "scripts.evil", "rows": 5})
    assert response.status_code == 200
    assert called["module"] == "scripts.run_full_demo"
    assert "scripts.evil" not in called["args"]


def test_route_returns_structured_failure_on_demo_runner_error(monkeypatch) -> None:
    def _fake_runner(*, repo_root, module, args=None, timeout_seconds=25):
        class _Result:
            ok = False
            parsed_json = None
            stdout = ""
            stderr = "boom"
            returncode = 2
            error = "script exited non-zero"
            __dict__ = {
                "ok": False,
                "module": module,
                "returncode": 2,
                "parsed_json": None,
                "stdout": "",
                "stderr": "boom",
                "error": "script exited non-zero",
            }

        return _Result()

    import agent_arena.api.routes as routes

    monkeypatch.setattr(routes, "run_internal_demo_script_only", _fake_runner)
    client = TestClient(create_app())
    response = client.post("/demo/run-full-demo", json={})
    assert response.status_code == 502
    payload = response.json()["detail"]
    assert payload["error"] == "script exited non-zero"
    assert payload["returncode"] == 2
