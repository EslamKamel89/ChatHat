# Phase 03 implementation notes

[Phase tracker](phase_3.md) · [Overall progress](../progress.md)

## P03-I01 Platform operator access

Completed 2026-12-30. [Step requirements](../../chathat-implementation-plan.md#p03-i01--implement-platform-operator-access) · [Repeat the demonstration](../../../commands.md#staff-access)

### Access decisions

- Migration `0008_staff_access` adds platform operators, staff sessions and staff events. Operators have no organization membership. The trusted API shell creates an operator without access. Authorization is explicit. Disabling permanently retires the username and revokes all its sessions in the same transaction.
- Bootstrap events identify the actor as `bootstrap`. Individual attribution relies on shell access logs. Login and logout events record the operator ID, action and target. Session tokens and passwords stay out of audit records.
- Sign-in checks the configured public origin, credentials and staff permission. Production requires HTTPS. The browser receives a separate eight-hour staff cookie. Each protected request checks expiry, operator status and permission. Logout validates CSRF and records a single successful revocation even under concurrent requests.
- English is the default. The language cookie selects Arabic and right-to-left layout across customer and staff pages. Shared handlers distinguish browser navigation, HTMX requests and API errors.

### Verification on 2026-12-30

Using the [development helpers](../../../commands.md#bash-helpers), the following checks ran against the checkout.

```bash
chathat_api python -m pytest -q src/chathat/staff src/chathat/localization src/chathat/core/tests/application/test_errors.py --tb=short
chathat_api python -m pytest -v --tb=short
node src/chathat/staff/tests/infrastructure/access.cjs
```

- The focused run passed 20 tests. The first full run passed 155 and failed the Compose contract because the API image contained an older copy of `compose.yaml`. Rebuilding the API and Nginx images and refreshing the services resolved it. The unchanged serial suite passed 156 tests with 105 warnings and no skips. PostgreSQL tests used isolated databases on `test-db`.
- [Staff tests](../../../src/chathat/staff/tests/routes/test_access.py) covered bootstrap replay, migration downgrade and upgrade, session replacement, direct customer denial, origin and CSRF rejection, permission loss, expiry, disablement, concurrent logout and persisted audit records.
- Playwright ran through Nginx in a disposable Compose project. The operator signed in, signed out and signed in again. Missing CSRF left the session active. After disablement, refresh returned to staff sign-in. A customer owner could not enter. Direct non-HTML access without a session returned 403 in pytest.
- Browser checks also passed for theme persistence, mobile Arabic layout, translated fragments, localized 404 recovery, expired customer sessions, unsaved form warnings and invitation continuity.
- In a separate temporary development project, the demo command created Northstar and Cedar, then reported zero new organizations on replay. PostgreSQL showed two accounts per organization with exactly one owner each. Both temporary projects were removed.
- Black, pinned Jinja Prettier, Ruff, mypy and the Nginx frontend build passed.

## P03-I02 Batch 1

Verified 2027-01-02. The [organization and user directory](../../chathat-implementation-plan.md#p03-i02--implement-organization-and-user-directory) remains open. [Repeat the organization directory demonstration](../../../commands.md#staff-organization-directory).

### Direct platform permissions and organization access

- Migration `0009_platform_permissions` preserves active staff access from `0008_staff_access` and introduces direct assignments with a composite primary key. Startup inserts missing permission codes without modifying existing grants. Downgrading restores the access flag but loses other grants and the permission-code field on audit records.
- The trusted [bootstrap command](../../../commands.md#staff-permission-commands) accepts individual codes, a list or `--all`. A row lock serializes changes for one operator. The transaction writes one audit event per changed permission. Replays do not add events.
- Each protected request checks the session, disabled status and current grants. Revoking `directory.view` removes the navigation link and blocks direct access. Revoking `staff.access` ends all staff sessions. Regranting access requires a fresh sign-in.
- **Staff → Organizations** shows only IDs and names, ordered by ID, with 20 rows per page. The server checks permission before processing pagination. Invalid page values return HTTP 400 with a first-page link.
- The localization middleware selects the language once per request. Pages, fragments and errors use the same translator.

### Verification on 2027-01-02

The API and Nginx images were rebuilt. The following checks ran in a dedicated Compose project with isolated PostgreSQL databases. Playwright used a separate temporary project and a loopback Nginx port.

```sh
python -m pytest -q src/chathat/staff src/chathat/localization src/chathat/core/tests/application/test_errors.py --tb=short
python -m pytest -v --tb=short
```

- Inside the API container, 37 focused tests passed. The full serial run passed 173 tests with 116 warnings and no skips. Coverage included migration round trips, seed replay, malformed CLI arguments, duplicate and concurrent grants, rollback on audit failure, session revocation, customer denial, pagination boundaries and literal translation keys in both catalogs.
- From the repository root, `node src/chathat/staff/tests/infrastructure/access.cjs` passed. Playwright saw the empty organization list, navigated 21 rows across two pages, returned to page one in mobile Arabic, then received HTTP 403 after directory revocation. Staff home remained available. Revoking all grants returned the browser to sign-in. Customer access was denied.
- Black, Jinja Prettier, Ruff, mypy and the frontend build passed. Temporary containers and networks were removed. Development data and Docker volumes were left intact.

### Remaining work

Batch 2 will add the paginated user list, organization filters, access levels and empty results. Verify switching workspaces, clearing the filter, malformed filters and direct access denial before completing the step.
