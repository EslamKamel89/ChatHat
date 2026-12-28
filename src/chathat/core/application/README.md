# Application setup

This package contains code that configures and manages the FastAPI application instance. The application factory in `src/chathat/main.py` connects these components.

| Module        | Responsibility                                                                                       |
| ------------- | ---------------------------------------------------------------------------------------------------- |
| `lifespan.py` | Manages startup and shutdown. Creates the configured database engine before marking the app ready. On shutdown it restores the config-only state and disposes the engine. |

As application setup grows, add modules here for middleware registration, exception handlers, and other instance configuration.

Feature routes, schemas, models, services, and tests belong in their respective feature directories.
