# ChatHat

**ChatHat** is a multi-tenant SaaS platform for creating AI-powered website chatbots. Organizations can configure and publish chatbots, connect reusable knowledge bases, upload documents, and embed a chatbot on their websites. ChatHat is designed to answer visitors using the organization's own content, offer support actions when information is insufficient, and provide administrators with conversation and answer-inspection tools.

> **Project status:** Phase 03 is underway. [Platform operator access](docs/progress-documentation/phase_03/phase_3_notes.md#p03-i01-platform-operator-access) is complete. ChatHat has password and Google sign-in, tenant-scoped roles, owner and member invitations, and dashboard pages for role management, organization profiles and account settings. [Staff access](commands.md#staff-access) uses separate credentials and a restricted bootstrap command. Operators with directory access can [browse organizations](commands.md#staff-organization-directory).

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
| [Implementation plan](docs/chathat-implementation-plan.md) | Phases, implementation steps with built-in verification. |
| [Development commands](commands.md) | Bash helpers for Docker Compose, pytest and Alembic. |
| [Development workflow](docs/development-workflow.md) | Checkpoint assignments, nine skills, batch approval and independent review. |
| [Overall progress](docs/progress-documentation/progress.md) | All phases, completed steps, task counts and next step. Update alongside every authorized phase progress change. |
| [Phase 01 progress tracker](docs/progress-documentation/phase_01/phase_1.md) | Task status, completion dates, evidence, notes, and phase exit criteria. |
| [Phase 02 progress tracker](docs/progress-documentation/phase_02/phase_2.md) | Identity, tenant authorization, invitations, and dashboard verification. |
| [Phase 03 progress tracker](docs/progress-documentation/phase_03/phase_3.md) | Staff access, the organization and user directory, plans and credits. |

## Development approach

For Phases 03–12, open the [phase map](docs/chathat-implementation-plan.md#phase-map) and follow the **Try it** paragraph in each step. The [overall tracker](docs/progress-documentation/progress.md) links to every phase. Examples describe planned behavior until the corresponding step is verified.

Codex implements and tests one batch at a time. The developer reviews the changes before staging. Follow the [development workflow](docs/development-workflow.md) for assignments, corrections and approval. Development and testing use Docker Compose with Nginx as the HTTP entry point.

Use [Functional Core, Imperative Shell](docs/development-workflow.md#functional-core-imperative-shell). Start reading a use case at its coordinator. It shows the sequence of decisions and effects, including what happens on failure. Keep application calls at most three levels deep.

## Getting started

Install Docker with Compose V2. On a fresh checkout, copy `.env.example` to `.env`
and set `CHATHAT_DB_PASSWORD` and `CHATHAT_PGADMIN_PASSWORD`. Use a URL-safe
database password. Keep `.env` local.

Set `CHATHAT_PUBLIC_ORIGIN` to the single origin staff use in their browser.
The development default is `http://127.0.0.1:8000`. If you change
`CHATHAT_DEV_PORT`, update the origin to match. Use the lowercase scheme and
host, plus the port only if it is nonstandard. Omit the trailing slash, path,
credentials, query and fragment. Production requires HTTPS, for example
`https://staff.example.com`. Invalid settings stop API startup.

When a proxy terminates TLS, keep the public HTTPS origin and forward the
browser's `Origin` header unchanged. Staff sign-in compares it directly with
`CHATHAT_PUBLIC_ORIGIN`, independently of the proxy's internal address.
Missing, duplicate or mismatched headers return HTTP 403. See
[staff access](commands.md#staff-access) for a local check.

Apply migrations in a one-off API container before starting the server. The
server seeds shared customer roles and the platform permission catalog before readiness.

```sh
docker compose -f compose.yaml -f compose.dev.yaml run --rm --build api python -m alembic upgrade head
docker compose -f compose.yaml -f compose.dev.yaml up --build -d --wait
curl --fail --silent --show-error http://127.0.0.1:8000/health
```

Nginx returns `{"status":"ok"}`. If you set `CHATHAT_DEV_PORT`, use that port.
Python source changes reload the API. Rebuild after changing dependencies,
migrations, or image-baked configuration.

Inspect the applied revision on the local development database:

```sh
docker compose -f compose.yaml -f compose.dev.yaml exec api python -m alembic current
```

Open `http://127.0.0.1:8000/` for the public home page. Choose Get started to
create a workspace at `/register` or sign in at `/sign-in`. Signed-in users see a
dashboard link instead.

When a session is missing or expired, opening a protected dashboard page
in the browser redirects to `/sign-in` with HTTP 303. Staff home redirects
to `/staff/login`. A customer session alone cannot open staff home.
Signed-in users who lack a required permission receive HTTP 403.

Organization owners can create a 48-hour member or owner invitation and share
the generated link directly with its recipient. The recipient sets a password
and signs in with the invited email. The HTML dashboard lives at
`/dashboard/view`. Rebuild Nginx after editing `frontend/dashboard.css`, dashboard
template classes or frontend dependencies to refresh the compiled stylesheet.

Nginx serves files from `nginx/static/` at `/static/app/`. The image supplies
compiled dashboard styles at `/static/css/` and HTMX, its JSON encoder and Alpine at `/static/vendor/`.
Mounting only the app directory keeps the built files visible. The shared page
template loads the tab icon from `/static/app/favicon.svg`. The stylesheet sets
`--fx-noise` to `none` so daisyUI skips its embedded texture while the image
policy stays restricted to the same origin.

## Google sign-in and registration

Google is optional. Leave all four Google settings empty for password-only access.
To enable Google, configure `CHATHAT_GOOGLE_CLIENT_ID`, `CHATHAT_GOOGLE_CLIENT_SECRET`,
`CHATHAT_GOOGLE_REDIRECT_URI` and a private random `CHATHAT_GOOGLE_OAUTH_COOKIE_KEY`
of at least 32 characters in the local environment. Register the exact callback URL
with Google, for example `http://127.0.0.1:8000/auth/google/callback` in development.
Recreate the API container after changing settings and open the app on that same host.

- On `/register`, enter the organization name and choose **Sign up with Google**.
  HTMX posts only the name to `/auth/google/register`. A new verified identity
  creates a workspace and owner. An already linked identity returns to its workspace.
- On `/sign-in`, choose **Sign in with Google**. Starting without a workspace name
  only signs in a linked identity. A matching email alone never links accounts.
- If Google is unavailable or authorization is canceled, retry or use your existing
  password. Registration and sign-in still support the password forms.

### Link Google to an existing account

Owners and members can open **Team dashboard → Account settings**
(`/dashboard/account`) to see whether Google is connected. Choose **Link Google
account** and authorize the Google account whose verified email matches your
ChatHat email. Stay signed in to the same ChatHat session until you return.

After linking, Account settings shows **Connected**. Your password still works.
A canceled attempt can be retried. If your session changes, sign back in to the
original account before retrying. A Google identity already linked elsewhere
cannot be transferred through this flow.

## Organization profile

Open **Team dashboard → Organization profile** (`/dashboard/organization`) to
view your organization's name and ID, your signed-in email, your role and
whether you can view the member directory. The profile is read-only. It uses
the same organization and permission check as `GET /organizations/me`.

Owners always have access. Members need **View organization profile**
(`organization.read`). **View members** (`members.read`) is independent.
If an owner revokes profile access, the next dashboard load hides the link
and opening the profile directly returns HTTP 403.

## Roles and permissions

As an owner, open **Team dashboard → Members → Manage roles and permissions**
(`/dashboard/roles`). Create a custom role and choose which permissions to grant.
Editing its permissions affects every assigned member on their next request.
Only workspace roles are editable. Owners can also assign two shared roles.
**Member directory reader** grants only `members.read`. **Organization profile
reader** grants only `organization.read`. Each grant applies within the
member’s own workspace. Startup never assigns roles to users.

With a database configured, each API startup inserts missing shared roles in
one transaction before readiness. PostgreSQL enforces uniqueness by scope and
name, including during concurrent starts. Existing names and grants are left
alone, including same-name workspace roles. Changing an existing shared role’s
grants requires a separate migration. If seeding fails, startup stops.

Under **Member access**, select a role and choose **Save role**. Choose **No role**
to revoke the assignment. Owners always have full access. Each successful save
reloads the page, so save one form at a time.

## Platform permissions

Staff operators belong to no customer organization. Each operator receives direct
assignments through `platform_operator_permissions`. The composite key prevents
duplicate grants. Customer roles and permissions have no effect on staff access.

- `staff.access` allows sign-in and is required for every protected staff page.
- `directory.view` also enables **Staff → Organizations** and its read-only endpoint.

[Bootstrap commands](commands.md#staff-permission-commands) accept a single code,
a list or `--all`. Each request loads current grants from PostgreSQL. Revoking
`staff.access` ends all staff sessions for that operator. Other assignments
remain until revoked. Disable blocks access independently and clears grants
and sessions.

To add a permission, extend [PermissionCode](src/chathat/staff/models/access.py),
restart the API and enforce the new code in the relevant server route and
navigation. Startup inserts missing catalog entries without changing grants.
New codes require no schema migration and no operator inherits them automatically.

Migration `0009_platform_permissions` converts active staff access from
`0008_staff_access` without granting directory access. Downgrading restores
the staff access flag. The older schema cannot retain other assignments or
the permission-code column on historical audit events.

## Frontend conventions

Use HTMX for customer requests. Customer sign-in, registration and invitation acceptance use
`hx-ext="json-enc"` and the required `X-ChatHat-Request` header. Successful
HTMX sign-in and registration responses redirect to the dashboard. Invitation
acceptance and sign-out redirect to sign-in. When a protected HTMX request
has no active session, `HX-Redirect` takes the browser to the appropriate
sign-in page. The response keeps HTTP 401 for customers or 403 for staff.
Customer sign-out, Google linking, invitation creation and role changes require the session’s CSRF header.
Invitation creation and member loading swap HTML fragments in place.

Declare form-encoded fields directly in FastAPI handlers with
`Annotated[..., Form(...)]`. Put length limits and format checks on the
fields. Keep JSON request models on endpoints that use `json-enc`. Map
validation failures containing credentials or tokens to safe messages and
never include the submitted values in the response.

Staff sign-in and sign-out use ordinary HTML forms. `POST /staff/login`
checks the public origin and validates `username` and `password`. Invalid
fields and incorrect credentials show the same localized HTTP 401 response.
`GET /staff` and `POST /staff/logout` use `StaffIdentityDependency` to check
the staff cookie, session expiry, operator status and `staff.access` on each
request. The home page supplies a hidden `csrf` field. A missing or incorrect
value returns HTTP 403 and leaves the session active. A valid submission
revokes the session and records the logout in one transaction.

Define each Alpine component as a **named function at the bottom of its
owning HTML template**. Call it from `x-data` with parentheses, for example
`x-data="acceptInvitation()"`. Each call returns a fresh object. Group state,
computed getters, lifecycle hooks and methods in Vue Options API style.
Keep bindings short and use unique function names within each page.

Put page functions in the `components` block inside a script with
`nonce="{{ script_nonce }}"`. The deferred Alpine script runs after the browser
has defined these functions. Shared feedback lives in `base.html` as
`requestFeedback()`. Define fragment functions in the parent page so HTMX
can insert script-free HTML. For example, `dashboard.html` defines
`invitationLink()` for `invitation_created.html`.

The acceptance page reads the invitation token from the URL fragment, clears
the fragment and binds the token to a hidden field. A missing token disables submission.

Interactive pages load same-origin HTMX, its JSON extension and standard Alpine.
Only these pages allow `unsafe-eval` for Alpine expressions. The server generates
a fresh script nonce per response. Keep untrusted data out of expressions and
scripts, and render errors as text.

### Browser errors

`src/chathat/core/middleware/errors.py` handles application errors across
public, customer and staff pages. HTML errors such as 403, 404 and 500 use
`src/chathat/core/templates/error.html` with the original status, a localized
message and a recovery link. JSON endpoints keep their API responses.

Keep recoverable form errors beside the form. A failed staff sign-in
renders a fresh form with a message. For HTMX errors the server sends a
localized JSON `detail` and `HX-Reswap: none`. The shared `requestFeedback()`
component displays the message as text and leaves the current fields intact.
Keep raw exception messages, credentials and tokens out of browser feedback.

### Language and direction

Choose **العربية** or **English** beside the theme button on any page.
English is the default even when the browser prefers Arabic. The
`chathat_language` cookie stores `ar` or `en` for one year on the current
host. Public pages, the customer dashboard and staff pages share this choice.
A missing or unsupported value falls back to English. The switch needs
JavaScript and cookies. Other open tabs use the new choice on their next request.

Changing languages reloads the page. Cancel the warning to keep unsaved
edits or copy a generated invitation link first. On the acceptance screen,
the link recipient can change language and still accept the invitation.
Changing languages after a failed staff sign-in opens a fresh sign-in page.
After a rejected logout token it returns to staff home. Neither action
resubmits the form.

Use `Jinja2Templates` for pages and HTMX fragments. The `localize` middleware
selects the catalog once per request. The base template sets `lang` from
`request.state.lang` and defines `__` for translation. In standalone fragments,
add `{% set __ = request.state.translate %}` at the top.

Add matching entries in `src/chathat/localization/catalogs/en.py` and
`ar.py`, grouped by feature. Use `{{ __("invite.ready") }}` for a label.
Only the first dot separates the group from the key, so
`{{ __("permissions.members.read") }}` looks up `members.read` in `permissions`.
Missing translations return the key or an optional second argument.

Full pages extend `src/chathat/core/templates/base.html` directly or through
a layout and include `{{ preferences() }}` in their header. The shared base
sets the document language and text direction. Use logical spacing and
isolate mixed-direction values with `bdi`. Translate built-in role names
only for shared presets. Preserve custom role names and tenant content.

### Layout and appearance

Every full page starts in dark mode unless the browser has a saved preference.
Use the sun or moon button to switch themes. The shared script
`/static/app/theme.js` reads `chathat.theme` from local storage before the
stylesheet loads and synchronizes open tabs. With storage disabled, the change
lasts until navigation. The landing page and organization profile load
the theme and language scripts without HTMX or Alpine.

Customer and staff dashboards each have a `dashboard_layout.html` in their
feature's template directory. Both extend the application base and put page
content in the `workspace` block. Each header has its own navigation and
uses the shared language and theme controls. The customer footer links back
to the public site. HTMX fragments inherit the current theme from the page.

In `src/chathat/staff/templates/`, `login.html` extends `auth_layout.html`
for the sign-in form and inline errors. Only an authorized staff request to
`/staff` renders `home.html` with the staff dashboard header and sign-out form.
Signing out ends the staff session and leaves any customer session active.

After each code change, [run Black and Prettier](commands.md#format-changed-files)
on the affected Python and HTML files respectively.

## Verification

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
