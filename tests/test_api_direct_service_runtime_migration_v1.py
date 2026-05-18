from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import create_app


def test_migrated_routes_use_direct_service_and_not_subprocess(monkeypatch) -> None:
    import agent_arena.api.routes as routes

    called = {"subprocess": 0}

    def _fake_runner(*args, **kwargs):
        called["subprocess"] += 1
        raise AssertionError("subprocess helper should not be called for migrated route")

    monkeypatch.setattr(routes, "run_internal_demo_script_only", _fake_runner)
    monkeypatch.setattr(routes, "run_round_direct", lambda mode="fixture": {"status": "OK", "mode": mode})
    monkeypatch.setattr(routes, "build_leaderboard_direct", lambda mode="fixture": {"status": "OK", "mode": mode})
    monkeypatch.setattr(routes, "build_manifest_direct", lambda: {"status": "OK"})

    client = TestClient(create_app())
    assert client.post("/arena/run-round").status_code == 200
    assert client.post("/arena/build-leaderboard").status_code == 200
    assert client.post("/arena/build-manifest").status_code == 200
    assert called["subprocess"] == 0


def test_remaining_allowlisted_runner_still_used_for_full_demo(monkeypatch) -> None:
    import agent_arena.api.routes as routes

    called = {"module": None}

    def _fake_runner(*, repo_root, module, args=None, timeout_seconds=25):
        called["module"] = module

        class _Result:
            ok = True
            parsed_json = {"status": "OK"}
            stdout = ""
            stderr = ""
            returncode = 0
            error = None

        return _Result()

    monkeypatch.setattr(routes, "run_internal_demo_script_only", _fake_runner)
    client = TestClient(create_app())
    response = client.post("/demo/run-full-demo", json={})
    assert response.status_code == 200
    assert called["module"] == "scripts.run_full_demo"
