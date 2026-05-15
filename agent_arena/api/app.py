from __future__ import annotations

from fastapi import FastAPI

from agent_arena.api.routes import router


def create_app() -> FastAPI:
    app = FastAPI(
        title="Agent Arena Local API",
        version="0.1.0",
        description=(
            "Local-only API boundary for Signal Arena v1. "
            "No live trading, no broker integration, no blockchain writes."
        ),
    )
    app.include_router(router)
    return app


app = create_app()

