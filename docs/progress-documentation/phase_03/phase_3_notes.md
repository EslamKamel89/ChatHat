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
