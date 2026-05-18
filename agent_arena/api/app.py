from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from agent_arena.api.agent_registration_api import router as registration_router
from agent_arena.api.guards import (
    check_rate_limit,
    extract_client_id,
    is_guarded_path,
    load_api_guard_config,
)
from agent_arena.api.demo_tournament_routes import router as demo_tournament_router
from agent_arena.api.routes import router


def _cors_origins(api_mode: str) -> list[str]:
    if api_mode == "restricted":
        raw = os.getenv("ANVIANTA_ALLOWED_ORIGINS", "")
        return [o.strip() for o in raw.split(",") if o.strip()]
    raw = os.getenv("ANVIANTA_CORS_ORIGINS", "")
    if not raw.strip():
        return ["*"]
    return [o.strip() for o in raw.split(",") if o.strip()]


def create_app() -> FastAPI:
    guard = load_api_guard_config()
    demo_mode = os.getenv("ANVIANTA_DEMO_MODE", "true").strip().lower() not in {"0", "false", "no", "off"}
    env_label = os.getenv("ANVIANTA_ENV", "demo")

    app = FastAPI(
        title="ANVIANTA — Agent Arena API",
        version="0.2.0",
        description=(
            "Auditable performance arena API with Keeta-compatible exploration paths. "
            "Demo/paper mode only. No live trading, no custody, no blockchain writes."
        ),
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins(guard.api_mode),
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    class ApiGuardMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            path = request.url.path
            if is_guarded_path(path):
                if guard.api_mode == "restricted":
                    expected_key = guard.external_api_key
                    provided_key = request.headers.get("X-ANVIANTA-API-KEY")
                    if not expected_key or provided_key != expected_key:
                        return JSONResponse(status_code=401, content={"detail": "Unauthorized API key for restricted mode."})
                if guard.rate_limit_enabled:
                    client_id = extract_client_id(request)
                    if not check_rate_limit(client_id=client_id, per_minute=guard.rate_limit_per_minute):
                        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded."})

            response = await call_next(request)
            if is_guarded_path(path):
                response.headers["X-ANVIANTA-API-MODE"] = guard.api_mode
                if guard.api_mode == "demo":
                    response.headers["X-ANVIANTA-DEMO-SAFETY"] = "Demo mode only. Not production-safe."
            return response

    app.add_middleware(ApiGuardMiddleware)
    app.state.demo_mode = demo_mode
    app.state.env_label = env_label
    app.state.api_mode = guard.api_mode

    app.include_router(router)
    app.include_router(registration_router)
    app.include_router(demo_tournament_router)
    return app


app = create_app()
