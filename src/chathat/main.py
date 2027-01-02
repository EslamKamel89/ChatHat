from fastapi import FastAPI

from chathat.auth.routes import sessions
from chathat.auth.routes.oauth import install_google_oauth
from chathat.core.application.lifespan import lifespan
from chathat.core.application.state import AppState
from chathat.core.middleware.errors import install_error_handlers
from chathat.core.routes.health import router as health_router
from chathat.core.settings.config import Config
from chathat.core.utils.debug import pr
from chathat.localization.services.templates import localize
from chathat.organizations.routes import dashboard
from chathat.organizations.routes.rbac import router as organization_rbac_router
from chathat.staff.routes import access, directory


def create_app(*, config: Config | None = None) -> FastAPI:
    resolved_config = config if config is not None else Config()  # type: ignore
    app = FastAPI(lifespan=lifespan, debug=resolved_config.debug)
    app.state.resources = AppState(config=resolved_config)

    app.middleware("http")(localize)
    install_error_handlers(app)
    app.include_router(health_router)
    app.include_router(sessions.router)
    app.include_router(access.router)
    app.include_router(directory.router)
    app.include_router(organization_rbac_router)
    app.include_router(dashboard.router)
    install_google_oauth(app, resolved_config)
    pr(
        {"database_configured": resolved_config.database_url is not None},
        "app.configured",
    )
    return app
