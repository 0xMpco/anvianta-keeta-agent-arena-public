from __future__ import annotations

from fastapi.testclient import TestClient

from agent_arena.api.app import create_app
from agent_arena.api.demo_tournament_routes import reset_demo_tournament_store
from agent_arena.api.guards import reset_rate_limiter


def _client() -> TestClient:
    return TestClient(create_app())


def setup_function() -> None:
    reset_demo_tournament_store()
    reset_rate_limiter()


def _register(client: TestClient, headers: dict[str, str] | None = None) -> None:
    response = client.post(
        "/external/agents/register",
        json={"agent_id": "guard_agent", "display_name": "Guard Agent"},
        headers=headers or {},
    )
    assert response.status_code in {200, 401, 429}


def test_demo_mode_allows_existing_calls(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_API_MODE", "demo")
    client = _client()
    _register(client)
    response = client.post("/external/decisions", json={"agent_id": "guard_agent", "action": "HOLD"})
    assert response.status_code == 200
    assert response.headers["X-ANVIANTA-API-MODE"] == "demo"


def test_restricted_mode_rejects_missing_api_key(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_API_MODE", "restricted")
    monkeypatch.setenv("ANVIANTA_EXTERNAL_API_KEY", "secret-key")
    client = _client()
    response = client.post("/external/agents/register", json={"agent_id": "guard_agent", "display_name": "Guard Agent"})
    assert response.status_code == 401


def test_restricted_mode_rejects_wrong_api_key(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_API_MODE", "restricted")
    monkeypatch.setenv("ANVIANTA_EXTERNAL_API_KEY", "secret-key")
    client = _client()
    response = client.post(
        "/external/agents/register",
        json={"agent_id": "guard_agent", "display_name": "Guard Agent"},
        headers={"X-ANVIANTA-API-KEY": "wrong"},
    )
    assert response.status_code == 401


def test_restricted_mode_accepts_correct_api_key(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_API_MODE", "restricted")
    monkeypatch.setenv("ANVIANTA_EXTERNAL_API_KEY", "secret-key")
    client = _client()
    response = client.post(
        "/external/agents/register",
        json={"agent_id": "guard_agent", "display_name": "Guard Agent"},
        headers={"X-ANVIANTA-API-KEY": "secret-key"},
    )
    assert response.status_code == 200


def test_rate_limiter_blocks_after_threshold(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_API_MODE", "demo")
    monkeypatch.setenv("ANVIANTA_RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("ANVIANTA_RATE_LIMIT_PER_MINUTE", "2")
    client = _client()
    resp1 = client.post("/external/agents/register", json={"agent_id": "guard_agent", "display_name": "Guard Agent"})
    resp2 = client.post("/external/agents/register", json={"agent_id": "guard_agent_2", "display_name": "Guard Agent 2"})
    resp3 = client.post("/external/agents/register", json={"agent_id": "guard_agent_3", "display_name": "Guard Agent 3"})
    assert resp1.status_code == 200
    assert resp2.status_code == 200
    assert resp3.status_code == 429


def test_wildcard_cors_not_active_in_restricted_mode(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_API_MODE", "restricted")
    monkeypatch.setenv("ANVIANTA_EXTERNAL_API_KEY", "secret-key")
    monkeypatch.delenv("ANVIANTA_ALLOWED_ORIGINS", raising=False)
    app = create_app()
    cors = [m for m in app.user_middleware if m.cls.__name__ == "CORSMiddleware"]
    assert cors
    assert cors[0].kwargs["allow_origins"] == []


def test_allowed_origins_respected(monkeypatch) -> None:
    monkeypatch.setenv("ANVIANTA_API_MODE", "restricted")
    monkeypatch.setenv("ANVIANTA_EXTERNAL_API_KEY", "secret-key")
    monkeypatch.setenv("ANVIANTA_ALLOWED_ORIGINS", "https://a.example,https://b.example")
    client = _client()
    response = client.options(
        "/external/agents/register",
        headers={
            "origin": "https://a.example",
            "access-control-request-method": "POST",
            "X-ANVIANTA-API-KEY": "secret-key",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "https://a.example"
