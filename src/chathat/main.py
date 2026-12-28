from fastapi import FastAPI

from chathat.auth.routes.oauth import install_google_oauth
from chathat.auth.routes.sessions import credentials_router as auth_credentials_router
from chathat.auth.routes.sessions import router as auth_router
from chathat.core.application.lifespan import lifespan
from chathat.core.application.state import AppState
from chathat.core.database.sessions import create_database
from chathat.core.routes.health import router as health_router
from chathat.core.settings.config import Config
from chathat.core.utils.debug import pr
from chathat.organizations.routes.dashboard import acceptance_router
from chathat.organizations.routes.dashboard import router as dashboard_router
from chathat.organizations.routes.rbac import router as organization_rbac_router


def create_app(*, config: Config | None = None) -> FastAPI:
    resolved_config = config if config is not None else Config()  # type: ignore
    app = FastAPI(lifespan=lifespan, debug=resolved_config.debug)
    database = (
        create_database(resolved_config.database_url)
        if resolved_config.database_url is not None
        else None
    )
    app.state.resources = AppState(
        config=resolved_config,
        database=database,
    )
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(auth_credentials_router)
    app.include_router(organization_rbac_router)
    app.include_router(dashboard_router)
    app.include_router(acceptance_router)
    install_google_oauth(app, resolved_config)
    pr({"database_configured": database is not None}, "app.configured")
    return app
