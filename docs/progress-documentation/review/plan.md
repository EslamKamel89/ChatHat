# ChatHat review · Phases 01 and 02

Ask “Walk me through Part 3 using walk-unstaged.” Cover one part per session, including unchanged code. Use plain text for the audio walkthrough. Verify each file and line before giving directions, follow one fictional example through calls and returns, then stop at the suggested breakpoint.

## Phase 01 · From startup to the first request

- [x] **Part 1. Is ChatHat ready?** Follow [Compose](../../../compose.dev.yaml#L12) into [create_app](../../../src/chathat/main.py#L15), settings, database setup and [lifespan](../../../src/chathat/core/application/lifespan.py#L12). Send GET /health through [Nginx](../../../nginx/default.conf#L17). Pause in [health](../../../src/chathat/core/routes/health.py#L15) on the started flag. What does a successful response prove?

  For context as needed, see how [Alembic builds the schema](../../../migrations/env.py#L88) and [CI runs pytest](../../../.github/workflows/ci.yml#L33).

## Phase 02 · Follow one organization

- [x] **Part 2. How does Maya become Northstar’s owner?** Follow the [registration form](../../../src/chathat/organizations/templates/register.html#L12) into [registration](../../../src/chathat/auth/routes/sessions.py#L44) through the organization and user writes, [session creation](../../../src/chathat/auth/services/authentication.py#L49) and [session cookie](../../../src/chathat/auth/services/cookies.py#L21). Follow the cookie into the [dashboard](../../../src/chathat/organizations/routes/dashboard.py#L84). Pause in [require_identity](../../../src/chathat/auth/dependencies/identity.py#L63) on user.organization_id.

- [ ] **Part 3. How does Sam join Northstar?** Follow [Maya’s invitation form](../../../src/chathat/organizations/templates/dashboard.html#L128) through [issuance](../../../src/chathat/organizations/services/invitations.py#L24), [Sam’s invitation token](../../../src/chathat/organizations/templates/accept_invitation.html#L57), [form submission](../../../src/chathat/organizations/templates/accept_invitation.html#L15) and [acceptance](../../../src/chathat/organizations/services/invitations.py#L44) to the sign-in page. Pause at line 60 on invitation.accepted_at. Why can’t Sam reuse the link?

- [ ] **Part 4. Can Sam see the member list?** Maya [creates a Reader role](../../../src/chathat/organizations/routes/rbac.py#L159) and [assigns it to Sam](../../../src/chathat/organizations/routes/rbac.py#L250). Follow Sam’s [password login](../../../src/chathat/auth/routes/sessions.py#L103) and [Load members request](../../../src/chathat/organizations/templates/dashboard.html#L72) through the [tenant filter](../../../src/chathat/organizations/services/tenant_queries.py#L9) to the HTML fragment. Pause in [has_permission](../../../src/chathat/organizations/dependencies/rbac.py#L54) on role.permissions. Predict the result after Maya [removes access](../../../src/chathat/organizations/routes/rbac.py#L205).

- [ ] **Part 5. How does Google recognize Maya?** Assume Google is configured. Follow Maya as she [links Google](../../../src/chathat/auth/routes/oauth.py#L120), [signs out](../../../src/chathat/auth/routes/sessions.py#L163) and [signs back in](../../../src/chathat/auth/routes/oauth.py#L108). Compare the two paths through the [callback](../../../src/chathat/auth/routes/oauth.py#L134). Pause in [resolve_google_account](../../../src/chathat/auth/services/google_accounts.py#L23) on linked. Why does Maya return to Northstar?
