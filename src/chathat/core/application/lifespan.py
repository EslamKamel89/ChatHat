from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from chathat.core.application.state import get_app_state
from chathat.core.utils.debug import pr


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    app.state.started = True
    resources = get_app_state(app)

    pr("Ready to serve requests", "app.started")
    try:
        yield
    finally:
        app.state.started = False
        if resources.database is not None:
            await resources.database.engine.dispose()
        pr("Application resources released", "app.stopped")
