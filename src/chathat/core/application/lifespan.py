from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from chathat.core.application.state import AppState, get_app_state
from chathat.core.database.seed import seed_system_data
from chathat.core.database.sessions import create_database
from chathat.core.utils.debug import pr


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    initial = get_app_state(app)
    url = initial.config.database_url
    database = create_database(url) if url is not None else None
    try:
        if database is not None:
            async with database.sessions.begin() as session:
                await seed_system_data(session)
            pr("System data ready", title="startup.seed.committed")

        app.state.resources = AppState(config=initial.config, database=database)
        app.state.started = True
        pr("Ready to serve requests", "app.started")
        yield
    finally:
        app.state.started = False
        app.state.resources = initial
        if database is not None:
            await database.engine.dispose()
        pr("Application resources released", "app.stopped")
