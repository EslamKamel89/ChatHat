# ChatHat development commands

## Bash helpers

From the repository root, paste this block once per terminal session. Keep the same terminal open for the commands below.

```bash
chathat_dev() {
  docker compose -f compose.yaml -f compose.dev.yaml "$@"
}

chathat_api() {
  chathat_dev exec api "$@"
}

chathat_db() {
  chathat_api python -m alembic "$@"
}

chathat_bootstrap() {
  chathat_api python -m chathat.staff.commands.bootstrap "$@"
}
```

## Start the development stack

For a fresh database, follow steps 1–6 in order. On later starts with an
initialized database, repeat steps 2–3. Staff accounts, grants and demo data
persist across restarts.

### 1. Prepare the local environment

Start Docker with Compose V2 and load the [Bash helpers](#bash-helpers) from
the repository root. Keep your existing `.env` if you already have one.
On a fresh checkout, create it without overwriting an existing file.

```bash
test -f .env || cp .env.example .env
```

Set `CHATHAT_DB_PASSWORD` to a URL-safe password and set
`CHATHAT_PGADMIN_PASSWORD`. Keep both in your local `.env`. The examples
use `CHATHAT_DEV_PORT=8000` and `CHATHAT_PUBLIC_ORIGIN=http://127.0.0.1:8000`.
If you change the port, update the origin and the URLs below to match.

### 2. Create the schema and start the services

Run the migration in a one-off API container first. Wait for it to succeed
before starting the application.

```bash
chathat_dev run --rm --build api python -m alembic upgrade head
chathat_dev up --build -d --wait
chathat_dev ps
```

### 3. Verify startup and automatic system data seeding

**System data is seeded automatically.** Before the API reports ready,
[the startup handler](src/chathat/core/application/lifespan.py) runs
[`seed_system_data`](src/chathat/core/database/seed.py) in one transaction.
It inserts missing shared roles and platform permission codes. Repeated
starts preserve existing records. If seeding fails, the transaction rolls
back and startup stops. Inspect `chathat_dev logs api` for the cause.

```bash
chathat_db current
chathat_db heads
curl -fsS http://127.0.0.1:8000/health
```

The applied revision should match the repository head, currently
`0009_platform_permissions`. Nginx should return `{"status":"ok"}`.
To inspect the seeded records, run these read-only queries.

```bash
chathat_dev exec db psql -U chathat -d chathat -c 'SELECT name, permissions FROM roles WHERE organization_id IS NULL ORDER BY name;'
chathat_dev exec db psql -U chathat -d chathat -c 'SELECT code FROM platform_permissions ORDER BY code;'
```

| Seeded records | Expected values |
| --- | --- |
| Shared customer roles | Member directory reader (`members.read`), Organization profile reader (`organization.read`) |
| Platform permission codes | `directory.view`, `staff.access` |

Startup leaves staff accounts, permission assignments and demo customers
for you to create explicitly.

### 4. Create a staff operator and grant permissions

From a trusted administrator terminal, replace `islam` with your preferred
username. Enter a unique 12–256 character password at the hidden prompt.

```bash
chathat_bootstrap create islam
```

The new account starts without access. Choose **one** of the following grants.
For a local operator with every permission in the current release, run this command.

```bash
chathat_bootstrap grant islam --all
```

To explicitly select sign-in and directory access, use this command instead.

```bash
chathat_bootstrap grant islam staff.access directory.view
```

Both commands grant the same two codes today. Future codes require another
grant. Expect `Updated` when a change is made and `Unchanged` on replay.
See [staff permission commands](#staff-permission-commands) for revocation.

Sign in at [Staff sign-in](http://127.0.0.1:8000/staff/login) and select
**Organizations**. On a fresh database, expect **No organizations yet.**

### 5. Seed fictional customers

Run the [demo command](src/chathat/staff/commands/demo.py) only in local
development. Enter a separate 12–256 character password for the four demo
accounts when prompted.

```bash
chathat_api python -m chathat.staff.commands.demo
```

The first run should print `Created 2 organizations`. Repeating the command
should print `Created 0 organizations` and preserve the existing passwords.

| Organization | Owner | Member |
| --- | --- | --- |
| Northstar | `northstar.owner@example.com` | `northstar.member@example.com` |
| Cedar | `cedar.owner@example.com` | `cedar.member@example.com` |

### 6. Verify the initialized workspace

Refresh [Staff → Organizations](http://127.0.0.1:8000/staff/organizations).
You should see Northstar and Cedar. In a private browser window, open
[Customer sign-in](http://127.0.0.1:8000/sign-in) and use
`northstar.owner@example.com` with the demo password. Confirm that the
customer dashboard opens for Northstar and that visiting
[staff home](http://127.0.0.1:8000/staff) in that window takes you to staff
sign-in.

## Format changed files

After each code change, run Black on changed Python files and Prettier on changed HTML templates. Run from the repository root with Black installed. Run `npm --prefix frontend ci` once after checkout and again when the lockfile changes. Use the pinned Prettier CLI below so the root `.prettierrc.json` applies the `jinja-template` parser to HTML files under feature template directories. Avoid forcing the default HTML parser. Substitute your edited files, including new files. Skip a command if there are no changes of that type.

```bash
black src/chathat/organizations/routes/dashboard.py
frontend/node_modules/.bin/prettier --write src/chathat/organizations/templates/dashboard.html
```

Inspect the formatted diff before testing. Check Jinja blocks, HTML attribute quoting and inline scripts in the rendered pages. Rebuild Nginx when changing template classes or frontend dependencies.

## Run tests

Run one suite at a time. The persistence test restarts the isolated test-db service.

```bash
chathat_api python -m pytest -v
```

## Manage database migrations

### Check the database and migration history

Run `current` to see the applied revision and `heads` to see the latest revisions available in the repository.

```bash
chathat_db current
chathat_db heads
```

### Apply pending migrations

The API seeds shared roles and platform permissions before readiness. If the API cannot start because
the schema is missing, repeat the one-off migration and startup commands above.
With a running API, use the following command.

```bash
chathat_db upgrade head
```

### Create a migration

Choose one approach. Replace the example message with a description of your change. Alembic generates a fresh revision ID unless you supply a unique one with `--rev-id`.

Start with an empty migration to write the operations yourself.

```bash
chathat_db revision -m "Describe the schema change"
```

Or generate a draft from the model changes against an up-to-date database.

```bash
chathat_db revision --autogenerate -m "Describe the model change"
```

Review the generated file in `migrations/versions/` before applying it.

## Stop the development stack

This keeps the named database volumes.

```bash
chathat_dev down
```

## Staff access

Use the address configured in `CHATHAT_PUBLIC_ORIGIN`. The examples below
assume `http://127.0.0.1:8000`. Opening the form on `http://localhost:8000`
with that setting produces HTTP 403 on submission. If you change the public
address in `.env`, run `chathat_dev up -d --wait nginx` to apply it. Compare
the API setting with `location.origin` in the browser console.

```bash
chathat_api printenv CHATHAT_PUBLIC_ORIGIN
```

Use the helpers above after migrating and rebuilding the development stack. Restrict API shell access to trusted administrators. The bootstrap command uses that shell authority and records the actor as `bootstrap`. Keep individual administrator attribution in the shell access logs.

```bash
chathat_bootstrap create alex
chathat_bootstrap grant alex staff.access
```

Enter a unique 12–256 character password at the hidden prompt. Usernames start with a lowercase letter and use 3–64 lowercase letters, digits, dots, underscores or hyphens. Creation grants no access. Replaying creation preserves the original password.

Open [/staff/login](http://127.0.0.1:8000/staff/login) through Nginx. Switch themes and sign in. On [/staff](http://127.0.0.1:8000/staff), check that the theme carries over and **Home** is selected beside the **Staff** branding. Choose **العربية** to see the right-to-left dashboard. Switch back to **English**, select **Sign out** and confirm the sign-in form returns without staff navigation.

Sign back in. To check logout protection, open the browser console on the staff
home page and submit an empty form to the logout route.

```js
(await fetch("/staff/logout", { method: "POST", body: new URLSearchParams() })).status
```

Expect `403`. Reload the staff home and confirm the session is still active.

### Staff permission commands

Use one or more codes after the username. These examples show alternative ways to grant access.

```bash
chathat_bootstrap grant alex staff.access
chathat_bootstrap grant alex staff.access directory.view
chathat_bootstrap grant alex --all
```

Grant `staff.access` first or include it in the same command. Order does not matter.
An unknown code rejects the entire list. Replayed or repeated codes produce no duplicate
assignments or events. Each changed permission records the operator, code and action
in the same transaction. Disabled operators cannot receive grants.

Use `revoke` with the same syntax. Choose a command according to the access you want to remove.

```bash
chathat_bootstrap revoke alex directory.view
chathat_bootstrap revoke alex directory.view staff.access
chathat_bootstrap revoke alex --all
```

`--all` selects the codes supported by the current release. Use it on its own.
Revoking only `staff.access` ends existing sessions but keeps other assignments.
Granting it again requires a fresh sign-in.

### Staff organization directory

After applying migration `0009_platform_permissions`, use an authorized, active operator. Existing operators start without directory access.

```bash
chathat_bootstrap grant alex directory.view
```

Refresh staff home and choose **Organizations**. The read-only list shows organization IDs and names, ordered by ID, with 20 rows per page. With no workspaces, expect an empty state. With [fictional customers](#fictional-customers), look for Northstar and Cedar. Open `/staff/organizations?page=0` and use **First page** to recover.

```bash
chathat_bootstrap revoke alex directory.view
```

Reload the directory to verify HTTP 403. Staff home remains available and no longer shows the link. Repeating either command leaves the grant unchanged and adds no duplicate audit event.

### Disable a disposable staff operator

In another terminal with the helpers loaded, run this command for the disposable operator.

```bash
chathat_bootstrap disable alex
```

Refresh staff home and confirm the browser returns to `/staff/login`. Disable permanently retires the username and clears its assignments and sessions. A customer owner opening `/staff` without a staff session also goes to staff sign-in. A direct request without an HTML `Accept` header receives HTTP 403. Staff sessions last eight hours.

### Browser error checks

1. Open [/missing](http://127.0.0.1:8000/missing) and check the 404 page. Switch to **العربية**, confirm the direction changes and follow the link home. Switch back to **English**.
2. Try signing in at [/sign-in](http://127.0.0.1:8000/sign-in) with a fictional email and an incorrect password. The message should appear beside the form and the email should stay in place.
3. Sign in as a customer owner and open the [team dashboard](http://127.0.0.1:8000/dashboard/view). Sign out in a second tab, then select **Load members** in the first tab. The browser should return to `/sign-in`.

### Fictional customers

Run only in a local development workspace. The command checks the environment and Compose database address and prompts for a shared demo password. Keep it separate from staff credentials.

```bash
chathat_api python -m chathat.staff.commands.demo
```

Sign in as `northstar.owner@example.com`, `northstar.member@example.com`, `cedar.owner@example.com` or `cedar.member@example.com`. Repeating the command preserves existing passwords and reports zero new organizations. Conflicting account assignments abort the transaction.

## Check language switching

Rebuild the Nginx image and refresh the running service after changing shared
templates or their Tailwind classes.

```bash
chathat_dev up -d --build --wait nginx
chathat_api python -m pytest -v src/chathat/localization src/chathat/organizations/tests/routes/test_dashboard.py src/chathat/staff/tests/routes
```

Open [the home page](http://127.0.0.1:8000/) in a fresh browser session.
Choose **العربية**. Refresh, visit **/register** and **/staff/login** on
the same host and check for Arabic text and right-to-left layout. Type a
username, choose **English**, then cancel. The text and Arabic layout
should remain. Confirm the switch and check for English and left-to-right layout.

### Staff and localization browser check

With the default `chathat-api` and `chathat-nginx` images built, Chrome installed and the existing Playwright module available to Node (via `NODE_PATH` if external), run from the repository root.

```bash
node src/chathat/staff/tests/infrastructure/access.cjs
```

The script starts a separate Compose project with temporary PostgreSQL storage and a random loopback Nginx port. It sets the test API's public origin from that port and checks that a different origin is rejected. It verifies that a logout without a CSRF token leaves staff navigation available, then checks normal sign-out and revocation.

It also covers theme persistence, the English default, mobile Arabic layouts, translated HTMX fragments, localized 404 recovery, inline form errors, expired session redirects and invitation acceptance. Canceling a language change must preserve a selected permission, the invitation role, an entered email and a generated invitation link.

The script tears down the project on exit. A failed check exits nonzero.
