from fastapi import FastAPI

from chathat.auth.routes import sessions
from chathat.auth.routes.oauth import install_google_oauth
from chathat.core.application.lifespan import lifespan
from chathat.core.application.state import AppState
from chathat.core.middleware.validation_error import install_validation_error_handler
from chathat.core.routes.health import router as health_router
from chathat.core.settings.config import Config
from chathat.core.utils.debug import pr
from chathat.organizations.routes import dashboard
from chathat.organizations.routes.rbac import router as organization_rbac_router


def create_app(*, config: Config | None = None) -> FastAPI:
    resolved_config = config if config is not None else Config()  # type: ignore
    app = FastAPI(lifespan=lifespan, debug=resolved_config.debug)
    app.state.resources = AppState(config=resolved_config)

    install_validation_error_handler(app)
    app.include_router(health_router)
    app.include_router(sessions.router)
    app.include_router(organization_rbac_router)
    app.include_router(dashboard.router)
    install_google_oauth(app, resolved_config)
    pr(
        {"database_configured": resolved_config.database_url is not None},
        "app.configured",
    )
    return app
