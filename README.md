# ChatHat

**ChatHat** is a multi-tenant SaaS platform for creating AI-powered website chatbots. Organizations can configure and publish chatbots, connect reusable knowledge bases, upload documents, and embed a chatbot on their websites. ChatHat is designed to answer visitors using the organization's own content, offer support actions when information is insufficient, and provide administrators with conversation and answer-inspection tools.

> **Project status:** Phase 02 is complete. ChatHat has password and Google sign-in, tenant-scoped roles, owner and member invitations, and a dashboard shell. Phase 03 begins with plans and manual provisioning.

## Planned technology stack

| Area | Technology |
| --- | --- |
| Backend | Python, FastAPI, SQLModel, Alembic |
| Database and retrieval | PostgreSQL, pgvector, PostgreSQL full-text search |
| AI orchestration and memory | LangGraph, checkpointed conversations |
| Background processing | Celery, Redis |
| Dashboard | Jinja2, HTMX, Alpine.js, Tailwind CSS, daisyUI |
| Website integration | Embeddable JavaScript loader and isolated iframe widget, SSE streaming |
| Infrastructure | Docker Compose (development and production), Nginx reverse proxy |
| Testing | pytest |

## Documentation

| Document | Purpose |
| --- | --- |
| [Repository navigation index](CODEBASE_MAP.json) | File responsibilities and declared symbols. Search relevant entries, then inspect source; maintenance rules are in `AGENTS.md`. |
| [Product specification](docs/chathat-spec.md) | Product requirements, architecture constraints, confirmed decisions, and acceptance criteria. **Primary reference for what ChatHat must do.** |
| [Implementation plan](docs/chathat-implementation-plan.md) | Phases, implementation steps and paired pytest requirements. |
| [Development commands](commands.md) | Bash helpers for Docker Compose, pytest and Alembic. |
| [Development workflow](docs/development-workflow.md) | Checkpoint assignments, nine skills, batch approval and independent review. |
| [Overall progress](docs/progress-documentation/progress.md) | All phases, completed steps, task counts and next step. Update alongside every authorized phase progress change. |
| [Phase 01 progress tracker](docs/progress-documentation/phase_01/phase_1.md) | Task status, completion dates, evidence, notes, and phase exit criteria. |
| [Phase 02 progress tracker](docs/progress-documentation/phase_02/phase_2.md) | Identity, tenant authorization, invitations, and dashboard verification. |
| [Phase 01 and 02 review](docs/progress-documentation/review/plan.md) | Five guided code walkthroughs from application startup through Google sign-in. |

## Development approach

Codex implements and tests one batch at a time. The developer reviews the changes before staging. Follow the [development workflow](docs/development-workflow.md) for assignments, corrections and approval. Development and testing use Docker Compose with Nginx as the HTTP entry point.

## Getting started

Install Docker with Compose V2. On a fresh checkout, copy `.env.example` to `.env`
and set `CHATHAT_DB_PASSWORD` and `CHATHAT_PGADMIN_PASSWORD`. Use a URL-safe
database password. Keep `.env` local.

```sh
docker compose -f compose.yaml -f compose.dev.yaml up --build -d --wait
curl --fail --silent --show-error http://127.0.0.1:8000/health
```

Nginx returns `{"status":"ok"}`. If you set `CHATHAT_DEV_PORT`, use that port.
Python source changes reload the API. Rebuild after changing dependencies,
migrations, or image-baked configuration.

Apply and inspect migrations on the local development database:

```sh
docker compose -f compose.yaml -f compose.dev.yaml exec api python -m alembic upgrade head
docker compose -f compose.yaml -f compose.dev.yaml exec api python -m alembic current
```

Open `http://127.0.0.1:8000/` for the public home page. Choose Get started to
create a workspace at `/register` or sign in at `/sign-in`. Signed-in users see a
dashboard link instead.
Organization owners can create a 48-hour member or owner invitation and share
the generated link directly with its recipient. The recipient sets a password
and signs in with the invited email. The HTML dashboard lives at
`/dashboard/view`. Rebuild Nginx after editing `frontend/dashboard.css`, dashboard
template classes or frontend dependencies to refresh the compiled stylesheet.

Nginx serves files from `nginx/static/` at `/static/app/`. The image supplies
compiled dashboard styles at `/static/css/` and HTMX and Alpine at `/static/vendor/`.
Mounting only the app directory keeps the built files visible. The shared page
template loads the tab icon from `/static/app/favicon.svg`. The stylesheet sets
`--fx-noise` to `none` so daisyUI skips its embedded texture while the image
policy stays restricted to the same origin.

`base.html` loads the compiled Tailwind and daisyUI stylesheet, then defers
HTMX, the page’s `scripts` block and Alpine in that order. This lets
`dashboard.js` register its disclosure component before Alpine starts.
The landing page needs no additional scripts. Sign-in, registration, invitation acceptance and
dashboard sign-out share `forms.js` for JSON requests, errors and redirects.
On the acceptance page, `accept_invitation.js` clears the URL fragment and
adds the token when the browser builds the form data. A missing token disables
submission. Only the dashboard loads `dashboard.js` for invitation links,
disclosure controls and HTMX errors.

Run static checks and pytest inside the API container:

```sh
docker compose -f compose.yaml -f compose.dev.yaml exec api ruff check src migrations
docker compose -f compose.yaml -f compose.dev.yaml exec api mypy
docker compose -f compose.yaml -f compose.dev.yaml exec api python -m pytest -v
```

Pytest prepares isolated databases on `test-db` automatically. Run one suite
at a time per stack because the persistence test restarts that service.

Inspect or stop the stack:

```sh
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=100 api nginx db test-db
docker compose -f compose.yaml -f compose.dev.yaml stop
```

`stop` preserves containers and database volumes. Start the stack again with `up`.

## Repository

[github.com/EslamKamel89/ChatHat](https://github.com/EslamKamel89/ChatHat)
