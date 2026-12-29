# ChatHat — Implementation Plan

> **Status:** Revision 1.6. See [overall progress](progress-documentation/progress.md) for the current step.
> **Baseline** `docs/chathat-spec.md` v0.4.6, including TECH-014–TECH-015, Q001–Q061, and INFRA-001–INFRA-006.\
> **Repository:** https://github.com/EslamKamel89/ChatHat  
> **Created:** 2026-11-08  
> **Repository inspection:** On 2026-11-08, the repository contained documentation including `docs/chathat-spec.md` and `docs/chathat-implementation-plan.md`; no application code was present in the inspected tree.

## Development contract

Follow the [development workflow](development-workflow.md). Codex implements each step directly, writes and runs deterministic pytest coverage, and presents each verified batch for developer review before staging. Inspect the checkout and actual test results for implementation state. The specification governs requirements and this plan governs order.

Every user-facing step includes a reachable, working UI connected to the backend and verified end to end. Apply the [feature completion criteria](development-workflow.md#feature-completion) before advancing. Do not defer the first usable interface to Phase 10.

Use real PostgreSQL/pgvector, Redis and Celery when verifying their behavior. Mock external providers. Include permission failures, boundaries, rollback and tenant isolation where relevant.

**One ID per step.** From Phase 03, `Pxx-Iyy` covers implementation, the **Try it** demonstration and the required **Verify** checks. Write and run tests alongside each batch. Keep the step open until its checks pass and evidence is recorded. Each phase also requires a clean database migration and an end-to-end demonstration. Phases 01 and 02 retain their original identifiers for historical evidence.

**Container execution contract:** All development and production services run under Docker Compose. Nginx is a separate Compose service and the only public HTTP entry point; FastAPI runs behind it. Introduce the Dockerfile, base/dev Compose files, Nginx and PostgreSQL/pgvector in Phase 01. Add Redis/Celery when needed in Phase 05, and Celery Beat when scheduled jobs first require it. Tests and Alembic run in containers; production uses a Compose override, TLS, persistent data, backups, and hardened network exposure.

**Non-negotiable architecture:** Shared PostgreSQL tables with strict tenant isolation (Q056); canonical document embeddings across KBs (Q057); complete original messages in authoritative LangGraph checkpoint state with derived context and transcripts (Q058/Q061); monthly AI credits with atomic reservations and measured settlement (Q059); manual plan provisioning before paid launch, payment integration before charging customers (Q060). Keep separate trace/evidence snapshots as required by the spec, without creating a second authoritative conversation transcript.

**Feature packages (TECH-014)** — Use plural responsibility subpackages such as `routes/`, `schemas/`, `models/`, `services/`, and `dependencies/` as they are needed. Keep routes, schemas, models, services, dependencies, and other feature-specific code under `src/chathat/<feature>/`. Keep feature tests in responsibility subpackages under that package's `tests/` directory (for example, `tests/routes/`, `tests/services/`, and `tests/database/`), with package markers, helpers alongside their tests, and shared fixtures in the nearest applicable `conftest.py`. Create groups as needed rather than a flat list of test modules; core Docker/Nginx tests use `tests/infrastructure/`. The factory in `src/chathat/main.py` assembles the app and registers feature routers. [Specification §2.2](chathat-spec.md#22-feature-packages)

**Application setup** — Use `src/chathat/core/application/` for components that configure and manage the FastAPI application instance. Keep startup and shutdown in `core/application/lifespan.py`; add middleware registration, exception-handler registration, and other instance configuration modules here as needed. The factory in `src/chathat/main.py` connects these components. Feature routes, schemas, models, services, and tests remain in their respective feature directories. See the [application setup README](../src/chathat/core/application/README.md).

**Scope gates, not extra questionnaires:** Before implementing provider-specific integrations, select a compatible provider and validate contracts. Before production release, resolve payment eligibility, data protection, retention, operational budgets and measurable release thresholds. These do not block planning or the early phases.

## How to verify a step from Phase 03 onward

Each **Try it** paragraph is a reproducible demonstration for the step. Deliver the smallest working path first. For each additional action, connect the route, storage, permissions and UI before starting another action. Repeat the demonstration after a refresh or restart where applicable. Test a meaningful failure and verify which data changed. A phase exit combines working steps.

- **Browser evidence.** Starting at P03-I01, exercise the actual controls through Nginx. Establish Playwright coverage for the first staff journey and extend it with each feature. Obtain dependency approval before installation. Record browser observations alongside pytest results. Template assertions alone cannot establish that clicks, redirects and partial updates work.
- **Repeatable demo.** Start a restricted, idempotent development-only command in P03-I01. Prepare fictional Northstar and Cedar organizations with distinct owners and members. Extend the same scenario with test plans, bots, shared knowledge bases and a TXT refund policy as they become available. Keep staff bootstrap separate. Never run demo setup during production startup or against automated test databases. Use isolated fixtures for automated checks. Verify a second run creates no duplicates.
- **Two perspectives.** Use customer navigation for customer outcomes and separately authenticated staff navigation for operations. Add each staff view with its feature, checking its own permission and redaction. Every tenant-owned action must still reject foreign identifiers, even on direct requests.
- **Localization from the start.** Introduce translation catalogs and direction-aware layouts with the staff shell. Include new labels, errors, empty states and HTMX fragments as each screen ships. Smoke-test a right-to-left fixture early. Phase 10 completes coverage and language choice once the supported list is approved.
- **External services.** Keep provider boundaries deterministic in automated tests. Demonstrate costs with explicit synthetic amounts in isolation until pricing is approved. No live chargeable operation may bypass reservations or invent a conversion rule. Feature previews stay private until their release gates pass.
- **Internal work.** When no human-facing UI exists, provide an executable integration scenario or operational drill with observable pass and failure conditions. Include the exact safe command and expected result in the delivery notes.

## Phase map

[Staff access and credits](#phase-03--plans-entitlements-and-credit-ledger) · [Chatbots](#phase-04--chatbot-configuration-and-knowledge-base-relationships) · [Documents](#phase-05--document-library-and-asynchronous-ingestion) · [Playground](#phase-06--retrieval-and-grounded-rag-answers) · [Memory](#phase-07--checkpoint-authoritative-conversations-and-memory) · [Widget](#phase-08--streaming-website-widget-and-domain-security) · [Operations](#phase-09--answer-inspection-operations-and-privacy) · [Localization](#phase-10--internationalization-and-customer-ready-dashboard) · [Billing](#phase-11--payments-and-subscription-lifecycle) · [Release](#phase-12--production-compose-operations-and-release)

| Phase | Focus | Steps |
|---|---|---:|
| 01 — Containerized application foundation | Organize FastAPI by feature and run it inside Docker Compose with Nginx, typed settings, PostgreSQL/pgvector, Alembic and pytest/CI. | 7 |
| 02 — Organizations, identity and authorization | Establish shared-table multi-tenancy and secure organization-level access before introducing tenant-owned features. | 5 |
| 03 — Plans, entitlements and credit ledger | Give staff a separate workspace and make each plan and credit change visible to its intended audience. | 7 |
| 04 — Chatbot configuration and knowledge-base relationships | Build the chatbot editor one usable action at a time. | 7 |
| 05 — Document library and asynchronous ingestion | Finish a complete TXT path before adding other formats. Show every processing stage in the document library. | 8 |
| 06 — Retrieval and grounded RAG answers | Grow one dashboard playground from search results to an inspectable, single-turn answer. | 8 |
| 07 — Checkpoint-authoritative conversations and memory | Extend the playground into recoverable multi-turn chat while keeping original messages authoritative. | 7 |
| 08 — Streaming website widget and domain security | Use a reusable test website on a separate origin and evolve the visitor experience there. | 8 |
| 09 — Answer inspection, operations and privacy | Extend the evidence and diagnostics already attached to answers. Give operators safe ways to investigate and recover failures. | 5 |
| 10 — Internationalization and customer-ready dashboard | Finish translations and refine existing journeys across pages, languages and viewports. | 4 |
| 11 — Payments and subscription lifecycle | Exercise the full payment journey in a provider sandbox before taking live payments. | 3 |
| 12 — Production Compose, operations and release | Rehearse deployment, recovery and measurable release gates through Nginx on isolated infrastructure. | 5 |
| **Total** | | **74** |

## Phase 01 — Containerized application foundation

**Focus:** Establish the same Docker Compose service architecture for local development and production from the beginning. Every implementation is followed immediately by its pytest verification. Nginx is a required service, not a deployment-only afterthought.

**Exit deliverable:** `docker compose -f compose.yaml -f compose.dev.yaml up --build` starts Nginx → FastAPI and PostgreSQL/pgvector; migrations and pytest run inside containers, with no host-installed application dependencies.

### P01-I01 — Implement: FastAPI package and application factory

Create `pyproject.toml`, `src/chathat/`, a FastAPI application factory, typed routers, lifespan, and `/health`. Explain app initialization versus request lifecycle, dependency boundaries, and why the app factory enables isolated tests. The initial code is runnable without external infrastructure.

### P01-T01 — Test: FastAPI package and application factory

Use pytest with `TestClient` or `httpx.AsyncClient`/`ASGITransport` and an explicit lifespan manager as appropriate. Verify routing, lifespan initialization/shutdown, health response and startup errors.

### P01-I07 — Implement: Organize the application foundation by feature

This pair runs after P01-T01 and before P01-I02. It uses new IDs so the original task references stay valid.

Move the health router to `src/chathat/core/routes/health.py` and its response schema to `src/chathat/core/schemas/health.py`, lifespan to `src/chathat/core/application/lifespan.py`, and the existing app tests to `src/chathat/core/tests/application/test_app.py`. Use `core/application/` for application-instance setup as described in its [README](../src/chathat/core/application/README.md), with `main.py` wiring those components into the factory. Adjust imports and remove the empty top-level API package after its health module moves. Keep `chathat.main:create_app` as the installed entry point and preserve the health and lifespan contracts. Update affected entries in [`CODEBASE_MAP.json`](../CODEBASE_MAP.json) within the authorized refactor scope; keep task status and verification evidence in the progress documents.

### P01-T07 — Test: Verify feature-local test discovery and core behavior

From the repository root, run `uv run --locked pytest -q src/chathat/core/tests` and `uv run --locked pytest -q`. Both runs must discover and pass the same five existing tests. Verify HTTP 200 and 503 from `/health`, 404 for an unknown route, lifespan cleanup and app isolation, and startup failure propagation. Keep the failure injection at the lifespan name the factory actually resolves. Check the installed factory entry point and proceed to P01-I02 after verification.

### P01-I02 — Implement: Dockerfile and development Compose foundation

Create a reproducible `Dockerfile`, `.dockerignore`, `compose.yaml`, `compose.dev.yaml`, and `.env.example`. Containerize FastAPI with bind-mounted source and Uvicorn reload in development; use named networks, dependency/health semantics, and non-root image execution where practical. Explain image build versus container start, build context, bind mounts versus volumes, Compose project isolation, and `docker compose -f compose.yaml -f compose.dev.yaml` precedence. Avoid adding Redis/Celery before the relevant phase.

### P01-T02 — Test: Dockerized FastAPI and Compose configuration

Run pytest inside the FastAPI container; add pytest-driven subprocess/HTTP smoke checks that validate the Compose-rendered config and FastAPI health through its development interface. Verify rebuild/restart behavior, dependency installation, environment separation, and that the test command is reproducible from a fresh checkout. Use `docker compose config` as a supplementary validation, not a substitute for tests.

Verify that the container's pytest command discovers the feature-local core suite from the repository root inside the container.

### P01-I03 — Implement: Nginx Compose service and internal routing

Add Nginx to base/dev Compose with version-controlled `nginx/` configuration. Route public HTTP requests to FastAPI using Compose service DNS, serve appropriate static assets, set forwarded headers, and keep FastAPI's port internal by default. Explain `proxy_pass`, trusted proxy boundaries, upstream health, request-body limits and why SSE endpoints need `proxy_buffering off` and suitable timeouts. In development, Nginx may use HTTP; production TLS comes in Phase 12.

### P01-T03 — Test: Nginx proxy and network isolation

Use pytest HTTP integration tests against the **Nginx endpoint**, not merely the FastAPI container. Check health routing, forwarded host/protocol handling under trusted proxy configuration, static response routing, oversized upload rejection and an SSE fixture that proves events arrive progressively without buffering. Verify that application and database ports are not published externally in the production Compose model.

### P01-I04 — Implement: Typed settings and environment boundaries

Use `pydantic-settings` in `src/chathat/core/` for explicit development/test/production settings, environment overrides, secret redaction and dependency injection. Keep `.env.example` safe, actual credentials out of Git and secrets out of container images. Explain configuration loading and process startup versus per-request dependencies.

### P01-T04 — Test: Configuration and secret safety

Test settings precedence, invalid/missing production settings, secret masking, dependency override isolation and that no secret values appear in generated client-facing configuration or logs. Run tests through Compose.

### P01-I05 — Implement: PostgreSQL/pgvector, SQLModel and Alembic

Add PostgreSQL with pgvector to Compose using a persistent named volume and health checks. Create async engine/session ownership, SQLModel metadata, Alembic environment and first migration. Explain startup ordering versus readiness, database transactions, migration ownership, connection pooling and why pgvector integration tests require real PostgreSQL. Define a separate isolated test database/Compose project; never run tests against production or ordinary development data.

### P01-T05 — Test: PostgreSQL persistence and migration lifecycle

Use pytest integration fixtures against isolated PostgreSQL/pgvector. Verify extension availability, migration upgrade, constraints, rollback, session cleanup, data persistence after container restart and safe test teardown. Include explicit checks that tests cannot target the development/production database accidentally.

### P01-I06 — Implement: Containerized developer commands and CI

Define documented Compose commands for start/stop/logs, running Alembic and pytest, lint/type checks and a reproducible GitHub Actions pipeline. Prefer a dedicated test Compose override or profile that isolates test infrastructure. Explain one-off `docker compose run --rm` versus `exec`, exit-code propagation, deterministic dependencies, service health and CI artifact collection.

### P01-T06 — Test: Fresh-checkout reproducibility and CI contract

Execute the pytest suite inside the application image, run the migration smoke test from an empty test volume, verify the Nginx entry point and inspect CI failures. Test configuration validation and test-database isolation, then document exact passing commands and expected output.

**Phase 01 demonstration:** A new developer can start the system through Nginx, edit Python code and observe reload, run migrations, run pytest and inspect logs without installing Python/PostgreSQL/Nginx on the host.

## Phase 02 — Organizations, identity and authorization

**Focus:** Establish shared-table multi-tenancy and secure organization-level access before introducing tenant-owned features.

Keep authentication routes, identity dependencies, session and sign-in logic, auth-owned models, and tests together under `src/chathat/auth/`. Keep organization membership and role policy with the organization feature.

**Exit deliverable:** A tenant-safe authenticated dashboard.

### P02-I01 — Implement: Organization and account data model

Create organizations, users, memberships/invitations consistent with one organization per user, tenant keys, indexes and invariants.

### P02-T01 — Test: Organization and account data model

Test uniqueness, foreign keys, one-org membership and cross-tenant persistence constraints.

### P02-I02 — Implement: Email/password authentication

Implement password hashing, login/logout, secure cookie session, CSRF protection, identity dependency and account flows.

### P02-T02 — Test: Email/password authentication

Test authentication, invalid credentials, cookie flags, CSRF, session expiry and unauthorized access.

### P02-I03 — Implement: Google OAuth and account linking

Use Authlib's FastAPI/Starlette client for Google OpenID Connect discovery, authorization redirects, authorization-code exchange, and ID-token validation. Use short-lived state and nonce, enable S256 PKCE, and verify how the chosen state storage expires and consumes a flow. Register the exact public callback URL with Google. Resolve verified provider identity by `sub`, apply the agreed linking and organization assignment policy, and issue a ChatHat dashboard session after successful account resolution.

### P02-T03 — Test: Google OAuth and account linking

Stub Google's provider endpoints while exercising Authlib's callback path. Cover successful sign-in, invalid state and nonce, callback replay, and account collisions, including that a matching email alone grants no access to an existing tenant.

### P02-I04 — Implement: Custom RBAC and tenant-scoped policies

Implement owner-defined roles, permission assignment, permission dependencies and tenant-safe query helpers.

### P02-T04 — Test: Custom RBAC and tenant-scoped policies

Test permission matrix, privilege escalation, forged organization IDs and cross-tenant access.

### P02-I05 — Implement: Invitation and dashboard shell

Implement owner/member invitations, Jinja2 base layout, HTMX fragments, Alpine.js interactions, Tailwind/daisyUI setup.

### P02-T05 — Test: Invitation and dashboard shell

Test invitation lifecycle, permission-gated views, HTML responses and CSRF on HTMX mutations.

## Phase 03 — Plans, entitlements and credit ledger

**Focus** — Give staff a separate workspace and make each plan and credit change visible to its intended audience.

**Exit deliverable** — Provision a test workspace, verify the owner’s limits and reconcile its credit movements without a payment provider.

[Phase 03 tracker](progress-documentation/phase_03/phase_3.md)

### P03-I01 — Implement: Platform operator access

Implement [USR-005](chathat-spec.md#11-users-and-roles) and [AUTH-010](chathat-spec.md#3-organizations-authentication-and-authorization) with a separate PlatformOperator identity, credentials, session and server-side permissions. No customer membership or organization_id. Document a restricted bootstrap command to create, authorize and disable staff. Add a staff sign-in page, restricted home and sign-out. Deliver sign-in first, then test revocation and customer denial. Introduce the demo command, Playwright coverage and translation catalog alongside this journey.

**Try it** — Create a test operator, sign in through the staff page and sign out. Sign in again, then disable the operator during the active session. The next request loses access. A customer owner cannot enter.

**Verify** — Exercise session isolation, revocation, CSRF, denied direct requests, bootstrap replay and safe audit records for privileged actions. Verify the sign-in journey through Nginx.

### P03-I02 — Implement: Organization and user directory

Add permission-gated navigation, paginated organization and user lists, workspace filters and an empty state. Display only necessary account identifiers and access levels. Keep this view read-only.

**Try it** — From Staff → Users, switch between two fictional workspaces, page through users and clear the filter. Each row names the correct organization.

**Verify** — Check pagination, malformed filters, empty results and direct URL denial. Never expose credentials, private tenant content or unrelated fields.

### P03-I03 — Implement: Audit event explorer

Add a separate audit permission. Filter paginated events by workspace, action and actor. Distinguish customer and staff actors and show timestamp, action and target without raw payloads.

**Try it** — Issue a member invitation as a demo owner. Find its event in Staff → Audit events, then filter to the other workspace and see it disappear.

**Verify** — Test actor attribution, redaction, stable ordering and independent access to users and audit pages. Include platform events without a tenant.

### P03-I04 — Implement: Development plan catalog

Let authorized staff create and inspect development plans with entitlements, usage ceilings and monthly grants. Validate inputs and audit changes. Keep illustrative values out of production defaults.

**Try it** — From Staff → Plans, save a test plan and reopen it. Submit an invalid limit and see a field error with the saved plan intact.

**Verify** — Verify persisted values, validation boundaries, permissions and audit history. Confirm catalog actions alone cannot provision an organization.

### P03-I05 — Implement: Manual provisioning and owner plan view

Add a separate provisioning permission. Resolve the target organization server-side, preview the plan and confirm assignment without live payments. Show effective limits in the owner’s Plan page. Keep grant terms separate from booked credit movements until step 06.

**Try it** — Provision Northstar, then sign in as its owner and verify the plan and limits. A second owner sees only their own plan. Check the operator, action and target in Audit events.

**Verify** — Test entitlement enforcement, blocked downgrades using supplied usage fixtures, duplicate submission, forged targets, audit atomicity and no state change on denial. Repeat the limit checks with actual bots and documents in Phases 04 and 05. Customers cannot grant credits.

### P03-I06 — Implement: Credit ledger and reservations

Book each eligible plan grant once, including prior provisioning. Use append-only movements, atomic reservations and idempotency keys. Accept validated amounts from trusted callers only. Add owner Usage and authorized staff balance views.

**Try it** — In an isolated demo, reserve 30 of 100 synthetic credits. Refresh Usage and see 70 available and 30 reserved. Repeating the operation leaves the same balance.

**Verify** — Race reservations against PostgreSQL, test duplicate grants, insufficient funds, unauthorized reads and balance invariants. Never accept a client-selected charge.

### P03-I07 — Implement: Settlement and monthly periods

Settle measured usage supplied by pricing, release unused credits and handle adjustments, stale reservations and period changes. Show movements and period history. Keep Q059 conversion, retry and rollover policies open until approved.

**Try it** — Settle 20 of the 30 reserved demo credits. Usage shows 80 available, zero reserved and 20 consumed. Inspect a failed operation and advance an isolated test clock to the next period.

**Verify** — Test recovery after interruption, failed calls, retries, partial release and period boundaries using explicit test policies. Replaying after a price change must never reprice or charge twice.

## Phase 04 — Chatbot configuration and knowledge-base relationships

**Focus** — Build the chatbot editor one usable action at a time.

**Exit deliverable** — Create two bots, attach a shared knowledge base and publish an immutable configuration. Staff can inspect authorized counts and publication status.

[Phase 04 tracker](progress-documentation/phase_04/phase_4.md)

### P04-I01 — Implement: Create and list chatbots

Offer an owner a template picker, first draft, tenant-scoped list and edit link. Copy editable settings, preserve centrally managed policies and enforce plan limits. Add staff counts.

**Try it** — From Chatbots, create a bot from a template, refresh and reopen it. Try exceeding the test plan limit.

**Verify** — Verify independent template copies, plan enforcement, empty lists, invalid input and cross-organization denial.

### P04-I02 — Implement: Identity and visual preview

Edit name, logo, welcome message, colors, position, fonts, dimensions, launcher and message styles. Render a live dashboard preview using the saved settings.

**Try it** — Change the name and accent color, preview the launcher at two sizes, save and reopen. Invalid branding leaves the last valid draft intact.

**Verify** — Test validation, safe rendering, responsive layout, logo ownership and persistence. This is a visual preview until Phase 06.

### P04-I03 — Implement: Instructions and business rules

Add language settings and a draft editor for template prompts and customer guidance. Show which safety controls and retrieval strategies are managed by ChatHat.

**Try it** — Edit a return policy, reload the draft, then try to override a protected setting and see the change rejected.

**Verify** — Test validation, unauthorized updates and server enforcement of policy boundaries. Review rendered text without executing it.

### P04-I04 — Implement: Domains, availability and support

Configure permitted hosts, timezone, business hours, forced status and support destinations. Add a preview at a chosen time. Share policy evaluation with the later widget.

**Try it** — Preview an after-hours visit, force online, then remove the override. Confirm the scheduled offline state and support action return.

**Verify** — Test invalid hosts and links, daylight-saving boundaries, override persistence and tenant isolation. No public endpoint yet.

### P04-I05 — Implement: Knowledge-base management

Create, rename and list organization-owned knowledge bases with document counts, assignment status and an empty state.

**Try it** — From Knowledge, create Policies and rename it. Reopen it and confirm it starts with zero documents.

**Verify** — Test naming boundaries, persistence, permissions and attempts to open another workspace’s knowledge base.

### P04-I06 — Implement: Attach knowledge bases

Let managers attach or detach multiple authorized bases in a bot draft. Show each association from both the bot and knowledge-base pages.

**Try it** — Attach Policies to two bots. Remove it from one and confirm the other still lists it. Restore the attachment for the next demo.

**Verify** — Verify many-to-many constraints, repeat submissions, tenant and role checks and separation between draft and published scope.

### P04-I07 — Implement: Publish and manage revisions

Add draft comparison, publish, revision history, disable and safe removal. Resolve the effective version per new message. Expose minimal configuration status to staff.

**Try it** — Publish a bot, edit its draft and compare both previews. Republish and verify the first version stays unchanged. Disable the bot.

**Verify** — Test immutable revisions, atomic publish, forbidden publish, KB scope and version resolution for successive requests. Repeat with real turns in Phase 07 and public traffic in Phase 08.

## Phase 05 — Document library and asynchronous ingestion

**Focus** — Finish a complete TXT path before adding other formats. Show every processing stage in the document library.

**Exit deliverable** — Upload once, inspect the result, reuse it across bases, recover from a failure and verify immediate exclusion on deletion.

[Phase 05 tracker](progress-documentation/phase_05/phase_5.md)

### P05-I01 — Implement: TXT upload and library

Choose a knowledge base, validate plan limits and file content, store in S3-compatible storage and persist organization-owned metadata. Use SHA-256 to detect exact duplicates and offer the existing document.

**Try it** — Upload a TXT policy, refresh the library and open its pending details. A second upload points to the same document without another copy.

**Verify** — Check required membership, spoofed types, size and count limits, path safety, concurrent duplicates, tenant isolation and storage rollback.

### P05-I02 — Implement: Background processing status

Add Redis and Celery, durable jobs and attempts, delivery idempotency and HTMX progress. Start existing pending uploads. Show staff queue health and safe failure categories. Mark only completed stages, keeping unfinished content unpublished.

**Try it** — Watch a worker validate a pending document. Pause and resume the test worker and see the stored attempt status survive a refresh.

**Verify** — Use a real isolated queue, database, storage and worker. Test duplicate delivery, worker interruption and transaction boundaries. Never report ready after validation alone.

### P05-I03 — Implement: TXT extraction and reports

Run extraction in the worker. Add an authorized document detail view with escaped extracted text, stage results and a failure report. Retain failed sources.

**Try it** — Open the policy and compare its text with the original. An unreadable fixture shows a useful error and stays unpublished.

**Verify** — Test encoding, empty input, malformed content, rendering safety, report persistence and unauthorized reads.

### P05-I04 — Implement: Normalization and chunk inspection

Normalize text, split deterministically and preserve source offsets, ordering and version provenance. Add a paginated chunk viewer to document details.

**Try it** — Select a chunk and locate its source passage. Reprocess the same test input and compare boundaries.

**Verify** — Check deterministic output, Unicode, boundary cases, provenance and absence of duplicated chunks on retry.

### P05-I05 — Implement: Embeddings and atomic publication

Embed in batches using a provider adapter. Persist canonical pgvector data per organization, document and model version. Expose complete versions atomically. Show model version, chunk count and readiness. Apply credit rules before chargeable work.

**Try it** — Process a TXT upload to Ready. Compare document and vector counts and run a scoped retrieval smoke check. An interrupted batch exposes no partial version.

**Verify** — Check dimensions, publication races, model changes, retries, credit handling and KB reuse with real pgvector and a fake provider.

### P05-I06 — Implement: Additional file formats

Add PDF, DOCX, Markdown, CSV, XLSX and HTML one verified format at a time through the existing pipeline. Report skipped scanned pages and preserve page or sheet provenance.

**Try it** — Upload a fixture for each format and open its extraction report. Compare a mixed scanned PDF with one that has no readable pages.

**Verify** — Test malformed and malicious inputs, resource limits, partial PDF warnings, zero-readable failure and atomic publication for each format.

### P05-I07 — Implement: Retry failed ingestion

Expose attempt history, failure reasons and retry on the retained source. Add staff failure and storage summaries without exposing source text.

**Try it** — Induce a provider timeout in the demo, retry from Details and watch a new attempt reach Ready without uploading again.

**Verify** — Test duplicate clicks, concurrent workers, exhausted retries, no duplicate embeddings or charges and tenant-safe failure reports.

### P05-I08 — Implement: Reuse, replace and delete

Attach existing documents to additional bases, detach one reference, replace as a new document and confirm global deletion. Exclude immediately, then clean files and vectors asynchronously. Audit deletion and respect historical evidence retention.

**Try it** — Share a ready document across two bases, detach one and verify the other still works. Delete globally and watch cleanup finish.

**Verify** — Test canonical reuse, replacement isolation, retrieval exclusion, deletion races, cleanup retries and audit records. Repeat with historical snapshots once available.

## Phase 06 — Retrieval and grounded RAG answers

**Focus** — Grow one dashboard playground from search results to an inspectable, single-turn answer.

**Exit deliverable** — An authorized manager can ask a question, see the evidence and diagnose an unsupported answer before installation.

[Phase 06 tracker](progress-documentation/phase_06/phase_6.md)

### P06-I01 — Implement: Vector search playground

Open Test chatbot from a bot’s dashboard. Query real pgvector data using an embedding adapter and typed results. Enforce tenant, bot, published KB membership and ready version before ranking.

**Try it** — Ask about refunds. Open a matching passage and its source version. Detach the base, publish and repeat to see no match.

**Verify** — Test forged scope, shared documents, empty results, ordering, dimensions, query plans and deleted content. Restrict diagnostics to authorized managers.

### P06-I02 — Implement: Lexical search comparison

Add PostgreSQL full-text retrieval beside vector results with identical filters. Show branch ranks for the same input.

**Try it** — Search for an exact policy code and compare its lexical and semantic matches. Try a missing code.

**Verify** — Verify language fixtures, punctuation, empty input, indexing, query-plan smoke checks and equal isolation in both branches.

### P06-I03 — Implement: Hybrid ranking

Fuse branch results using Reciprocal Rank Fusion for the managed general strategy. Show ranks, deduplication and final selected passages. Keep policy selection server-side.

**Try it** — Search for a policy found by both branches. Inspect how the two rankings produce one result.

**Verify** — Check deterministic ties, one empty branch, duplicates, shared KB membership, limits and prevention of policy overrides.

### P06-I04 — Implement: Managed model gateway

Add a provider-neutral gateway with deadlines, bounded retries, compatible fallback, attempt tracing and measured usage. Provide a restricted staff diagnostic using a fixed test prompt. Use the ledger for all chargeable attempts. Before enabling real calls, obtain explicit pricing approval and implement versioned estimation and measured conversion outside the ledger. Verify that existing settlements retain their original pricing version.

**Try it** — Run the controlled prompt in an isolated environment. Simulate a primary timeout, inspect fallback and see a safe failure when both providers fail.

**Verify** — Stub providers and verify deadlines, usage reporting, approved pricing boundaries, no duplicate settlement and no customer model or credential controls.

### P06-I05 — Implement: First grounded answer

Connect retrieval, evidence assessment and generation in a minimal stateless LangGraph flow. Require retrieval signals and model assessment before answering. Show authorized evidence, effective configuration, usage and a safe unsupported branch from the first run.

**Try it** — In Test chatbot, ask a question answered by the TXT policy. Compare the answer with the passage. Ask an unrelated question and see a limitation instead of an invented answer.

**Verify** — Use fake model and embedding ports. Test supported and empty retrieval, document injection, failures, credit release, provenance and effective published scope.

### P06-I06 — Implement: Evidence sufficiency and support

Refine ambiguous, conflicting and weak evidence handling. Show managers why an answer was withheld and preview configured support links or contact options. Keep internal evidence out of visitor responses.

**Try it** — Compare a clear policy with conflicting passages and verify the latter offers the configured support path when evidence is insufficient.

**Verify** — Test threshold boundaries, model disagreement, unsafe links, prompt injection, fallback behavior and unsupported languages.

### P06-I07 — Implement: Contextual query rewriting

Retrieve the original query first. Conditionally rewrite ambiguous follow-ups using explicitly supplied sample context. Show both queries and the chosen retrieval path. Connect real history in Phase 07.

**Try it** — Try “How long does it take?” with and without a sample refund question. Inspect the rewrite decision and repeat with a standalone query.

**Verify** — Test ambiguity, multilingual fixtures, unchanged standalone queries, rewrite failure fallback, usage and scope preservation.

### P06-I08 — Implement: Answer diagnostics

Expand the preview to show candidates versus selected evidence, branch ranks, snapshots, latency, configuration, model attempts, usage and approved credit charges. Add staff aggregates for provider health and failures. Correlate each run without a second transcript.

**Try it** — Compare an empty search, a rejected answer and a provider failure. Locate the first stage that differs and reconcile measured usage with the ledger.

**Verify** — Verify redaction, authorization, missing stages, retry attribution, trace integrity and reconciliation. Only use approved pricing or labeled synthetic test amounts.

## Phase 07 — Checkpoint-authoritative conversations and memory

**Focus** — Extend the playground into recoverable multi-turn chat while keeping original messages authoritative.

**Exit deliverable** — Resume an interrupted conversation, review its evidence and confirm deletion across history and derived views.

[Phase 07 tracker](progress-documentation/phase_07/phase_7.md)

### P07-I01 — Implement: PostgreSQL checkpoint contract

Before committing to a schema, exercise the actual LangGraph checkpointer with scoped thread identities, full original messages, history reconstruction, serialization and cleanup. Document recovery limits across provider, checkpoint and ledger writes.

**Try it** — Run an isolated conversation, restart the process, reconstruct its history and delete it. Record equality, storage growth and rebuild time. Stop if the contract cannot be met.

**Verify** — Test forged thread IDs, checkpoint history and deletion, crash boundaries, long threads and projection rebuild performance using real PostgreSQL.

### P07-I02 — Implement: Persistent playground conversations

Bind each thread to a workspace and bot. Add new and resume controls, one active operation per thread, idempotent completion, evidence snapshots and checkpoint-linked traces. Start with bounded short conversations until windowing and summaries are verified. Enforce privacy and retention from the first durable write.

**Try it** — Send a question and follow-up, reload and reopen the same thread. Republish the bot between turns and compare the recorded revisions.

**Verify** — Test original messages, scope, basic serialization, duplicate sends, checkpoint failure and new settings on subsequent turns. At the temporary context limit, stop safely without truncating originals.

### P07-I03 — Implement: Conversation history

Add an authorized paginated conversation list and detail screen derived from checkpoints. Link each answer to its trace and make projections rebuildable.

**Try it** — Open a saved conversation, compare its original messages and inspect one answer. Rebuild an isolated projection and reopen the same thread.

**Verify** — Verify fidelity, stable paging, deleted sources, no extra transcript authority, cross-tenant denial and missing projection recovery.

### P07-I04 — Implement: Model context window

Derive a budgeted view of the most recent N individual messages. Show a privacy-safe context preview alongside the original transcript. Apply the approved context policy without mutating history.

**Try it** — Compare the last messages supplied to the model with the full thread using a controlled long fixture. Locate the current question exactly once.

**Verify** — Test counts, token budgets, exclusion of system and tool messages from history counts, no duplicate current request and safe handling of overflow.

### P07-I05 — Implement: Incremental summaries

Synchronously merge newly displaced messages before generation, persist the summary and cursor consistently, and enable long conversations once verified. Show summary coverage to authorized reviewers.

**Try it** — Pass the window boundary, inspect the summary and original text, then retry a failed update. The cursor advances only on success.

**Verify** — Check exact-once displacement, failures, compression, restart consistency, original fidelity and accounting for summary calls.

### P07-I06 — Implement: Concurrent turn handling

Extend serialization across processes and tabs. Show pending and completed states, disable duplicate sends and resolve repeated operation IDs from durable state.

**Try it** — Submit twice against the same thread from two test clients. Only one answer appears. An unrelated thread remains usable.

**Verify** — Race workers, duplicate IDs, retries and late completion. Verify one generation, checkpointed response and settlement per operation.

### P07-I07 — Implement: Recovery and retention

Recover interrupted work and reconcile ledger and checkpoint outcomes without assuming atomicity. Expose retention settings and deletion, with a 90-day default within platform limits. Show staff aggregate checkpoint health.

**Try it** — Restart during a turn, reopen it and inspect its outcome. Delete a demo thread and verify history, projections and associated traces disappear.

**Verify** — Test crash points, replay, retention expiry, authorized deletion, stale projections, backup lifecycle and independent tenant access.

## Phase 08 — Streaming website widget and domain security

**Focus** — Use a reusable test website on a separate origin and evolve the visitor experience there.

**Exit deliverable** — Install a published bot, ask a question, refresh and recover the completed answer without a duplicate charge.

[Phase 08 tracker](progress-documentation/phase_08/phase_8.md)

### P08-I01 — Implement: Domain management

Add authorized exact host and wildcard configuration, explicit test-mode restrictions and a public configuration check. Expose only published public fields. Keep the test site isolated from production.

**Try it** — Save an allowed host, check a matching origin and compare a lookalike domain. Disable the bot and repeat.

**Verify** — Test forged bot IDs, exact and wildcard boundaries, local and staging policy, host spoofing, disabled bots and minimal public data.

### P08-I02 — Implement: Loader and test website

Provide a copyable versioned snippet, floating and inline mounts, isolated cross-origin iframe and validated postMessage contract. Keep a dedicated test website in development Compose. Apply basic published styling.

**Try it** — Paste the snippet into the test site, load both layouts and open the iframe. Repeat on a denied origin.

**Verify** — Run browser checks for installation, CSP, parent and child origins, forged messages, responsive layout and script version compatibility.

### P08-I03 — Implement: First visitor message

Connect the installed widget to the existing durable conversation path. Bind an opaque or signed tab session and enforce availability, quotas, tenant isolation and layered baseline limits before chargeable traffic.

**Try it** — Send a question on the allowed test site and see a completed answer. Find the turn in the dashboard. Try a disabled or offline bot.

**Verify** — Test forged sessions, blocked hosts, distributed baseline limits, offline handling, credit settlement and absence of internal evidence or citations in the visitor UI.

### P08-I04 — Implement: Streaming responses

Send ordered partial, completion and error events through Nginx with SSE. Keep generation independent of the network connection and persist the completed response once.

**Try it** — Watch an answer appear in increments on the test website. Simulate a provider error and see a recoverable state.

**Verify** — Verify progressive delivery through the proxy, no buffering, event order, partial failure, server completion on disconnect and exactly-once persistence.

### P08-I05 — Implement: Same-tab continuity

Restore the authorized thread on refresh within the same tab. Isolate new tabs and document duplicate-tab and browser restore behavior under the chosen storage policy.

**Try it** — Refresh and continue the thread. Open a separate tab and confirm the old conversation is unavailable.

**Verify** — Test storage restrictions, expired sessions, new and duplicate tabs, closure semantics and attempts to resume another bot’s thread.

### P08-I06 — Implement: Reconnect and replay

Reconnect with the existing operation identifier and retrieve completed output from the authoritative checkpoint. Expose reconnecting and terminal states.

**Try it** — Disconnect mid-answer, wait for completion and reconnect. Compare the restored answer and usage with the dashboard.

**Verify** — Test reconnect before and after completion, duplicate submissions, worker interruption and no repeated generation, persistence or charge.

### P08-I07 — Implement: Published appearance and support

Render the full saved branding and schedules, forced overrides, offline links and optional contact form. Connect support delivery and spam controls. Keep unavailable bots from accepting chat requests.

**Try it** — Publish a new theme and verify the installed widget. Force offline, submit a test contact request and confirm receipt through the configured channel.

**Verify** — Test timezone changes, schedule boundaries, override removal, published version changes, invalid forms, spam and offline enforcement.

### P08-I08 — Implement: Abuse handling and accessibility

Complete IP, session, bot and organization protections, optional challenges, safe rate-limit feedback and staff abuse summaries. Exercise the whole widget by keyboard and on mobile.

**Try it** — Trigger a test limit, observe recovery, then complete a keyboard-only conversation on a narrow viewport.

**Verify** — Use distributed tests and Playwright for limit isolation, challenge failures, focus order, labels, mobile resizing, refresh and tab isolation.

## Phase 09 — Answer inspection, operations and privacy

**Focus** — Extend the evidence and diagnostics already attached to answers. Give operators safe ways to investigate and recover failures.

**Exit deliverable** — Explain an old answer after its source changes, diagnose a failed job and demonstrate scoped privacy cleanup.

[Phase 09 tracker](progress-documentation/phase_09/phase_9.md)

### P09-I01 — Implement: Historical answer inspection

Extend the existing transcript and answer views with immutable source versions, effective configuration, retrieval paths, candidate versus used chunks and privacy-safe model context. Enforce chatbot-management permission.

**Try it** — Change a policy, remove its old source and ask again. Compare both answers with their original evidence until retention or privacy deletion applies.

**Verify** — Test frozen evidence, expired traces, historical configuration, exact checkpoint correlation, redaction, safe rendering and foreign trace IDs.

### P09-I02 — Implement: Failure investigation

Propagate correlation IDs across FastAPI, Celery, LangGraph, providers and accounting. Add a restricted staff failure view with stage, safe reason, retry state and recovery outcome.

**Try it** — Induce an ingestion failure in the demo and follow one operation through a retry. Match its final status to the owner’s report.

**Verify** — Verify correlation across workers, failure alerts, retry lineage, access denial and absence of prompts, secrets or raw customer content in operational logs.

### P09-I03 — Implement: Service health and recovery

Unify staff summaries for queues, storage, model providers, credits, checkpoints and widget limits. Show stale indicators, recovery metrics and actionable alerts.

**Try it** — Stop an isolated worker and observe backlog growth. Restart it and see the alert clear after processing resumes.

**Verify** — Test delayed telemetry, interrupted consumers, duplicate jobs, reconciliation and restricted staff visibility.

### P09-I04 — Implement: Privacy and lifecycle controls

Coordinate authorized cleanup across checkpoints, evidence, read projections, files, vectors and backups. Show pending, failed and completed outcomes. Document exceptions for records subject to separate retention rules.

**Try it** — Trigger a scoped demo deletion and inspect the cleanup status. Verify that a second organization remains intact and an expired item cannot be restored into active views.

**Verify** — Test retention settings, interrupted cleanup, replay, backup restoration safeguards and least-privilege audit records.

### P09-I05 — Implement: Retrieval regression review

Create a repeatable evaluation using fictional multilingual queries, expected passages, unsupported questions and isolation cases. Compare ranking, grounding, fallback and latency with a stored test baseline.

**Try it** — Run the evaluation on two strategy versions. Open a changed case and identify which evidence or decision changed.

**Verify** — Test reproducibility with provider fakes, missing evidence, regression reporting and exclusion of customer data. Keep release thresholds explicit and subject to approval.

## Phase 10 — Internationalization and customer-ready dashboard

**Focus** — Finish translations and refine existing journeys across pages, languages and viewports.

**Exit deliverable** — Run a complete owner and visitor journey in supported locales, including right-to-left rendering, and reconcile reported usage.

[Phase 10 tracker](progress-documentation/phase_10/phase_10.md)

### P10-I01 — Implement: Locale selection and coverage

Complete translation catalogs for approved languages, user locale negotiation, fallback, localized validation and timezone presentation across the dashboard and widget.

**Try it** — Change language, submit an invalid form and reload. Verify navigation, validation and times in the selected locale.

**Verify** — Check missing keys, fallback, persisted preferences, HTMX fragments and date and number formatting. Keep the initial language list open pending approval.

### P10-I02 — Implement: RTL and responsive workflows

Complete RTL layouts, directional icons and mixed-script rendering for the dashboard, playground and embedded widget. Preserve keyboard and screen-reader access.

**Try it** — Use an RTL test locale on a phone-sized viewport. Open navigation, edit a bot and send a mixed-language message.

**Verify** — Check visual overflow, focus order, direction attributes, long strings, accessible labels and mobile layouts.

### P10-I03 — Implement: Onboarding and cross-page navigation

Integrate the existing overview, team permissions, chatbot customization, knowledge, conversations, support and installation workflows. Guide owners through the next unfinished action and preserve progress.

**Try it** — Start with a provisioned empty workspace. Create a bot, upload, preview, publish, install and inspect a conversation without direct URLs.

**Verify** — Run cross-page browser journeys with loading, empty, denied, retry and interrupted onboarding states. Repeat with a restricted member and each approved locale.

### P10-I04 — Implement: Usage reporting and reconciliation

Extend the Usage page from Phase 03 with authorized organization and chatbot breakdowns, limits, periods and approved cost reporting. Separate internal model costs from customer credit amounts.

**Try it** — Select a period and chatbot. Reconcile grants, reservations, releases and consumption with the organization total, including usage without a chatbot.

**Verify** — Verify concurrent activity, ledger reconciliation, visibility rules, timezone boundaries, adjustment history and unrelated organization denial.

## Phase 11 — Payments and subscription lifecycle

**Focus** — Exercise the full payment journey in a provider sandbox before taking live payments.

**Exit deliverable** — A verified sandbox event changes the correct subscription exactly once and a failed renewal has a visible recovery path.

[Phase 11 tracker](progress-documentation/phase_11/phase_11.md)

### P11-I01 — Implement: Provider and sandbox checkout

Confirm merchant eligibility, payouts, currency and tax obligations before choosing a provider. Add a provider adapter and owner checkout from Billing with pending, canceled and error states. Keep manual provisioning for development.

**Try it** — Choose a test plan, enter sandbox checkout and return. A browser success redirect alone cannot grant entitlements.

**Verify** — Mock external boundaries and test owner authorization, price and currency integrity, cancellation, provider outages and forged return URLs.

### P11-I02 — Implement: Verified subscription changes

Verify webhook signatures, deduplicate and reconcile out-of-order events. Update effective entitlements and show subscription status in Billing and staff reconciliation. Apply only approved grace and cancellation policies.

**Try it** — Replay a signed sandbox event twice. See one entitlement change in Billing and one corresponding grant. Simulate a failed renewal.

**Verify** — Test invalid signatures, replay, late events, cross-organization mapping, effective dates, failed renewals, grace and cancellation with controlled policy fixtures.

### P11-I03 — Implement: Billing portal and paid-launch gate

Expose invoices, subscription changes, downgrade checks and support or refund flows. Give authorized staff reconciliation tools. Block live onboarding until provider, legal and webhook gates pass.

**Try it** — Open an invoice, try a downgrade over the limit and recover a failed renewal. Reconcile the sandbox account across provider, plan and ledger.

**Verify** — Exercise checkout through verified activation, refund handling, downgrade rejection and accounting consistency. Confirm paid onboarding stays disabled when any gate fails.

## Phase 12 — Production Compose, operations and release

**Focus** — Rehearse deployment, recovery and measurable release gates through Nginx on isolated infrastructure.

**Exit deliverable** — A production candidate with verified HTTPS, rollback, recovery, security and performance evidence.

[Phase 12 tracker](progress-documentation/phase_12/phase_12.md)

### P12-I01 — Implement: Production Compose topology and immutable images

Create `compose.prod.yaml` extending the shared `compose.yaml`. Build/pin production-ready images, disable reload/bind mounts, configure Nginx as sole public service, internal Docker networks, PostgreSQL persistent storage, Redis, Celery worker/Beat as required, resource limits, health checks and restart policies. Define explicit Alembic migration execution and deploy/rollback procedure; avoid treating `depends_on` as application readiness or Compose as automatic multi-host HA.

**Try it** — Deploy an isolated release, apply migrations before API startup, recreate containers and roll back the image. Verify health and persisted data after each transition.

**Verify** — Use pytest to validate rendered production Compose configuration, published ports, environment requirements, health endpoints through Nginx, startup sequencing, migration idempotency, deploy/rollback smoke paths and data persistence across ordinary container recreation. Run on isolated disposable infrastructure.

### P12-I02 — Implement: Nginx HTTPS, SSE and proxy hardening

Configure valid TLS certificates, HTTPS redirect, security headers, trusted forwarded IP/protocol, host restrictions, upload body limits, static assets and SSE routes with buffering disabled and appropriate read/send timeouts. Explain proxy header spoofing, real client IP, cookie security and origin checks; Nginx rate limiting complements, but does not replace, application-layer per-tenant/session limits.

**Try it** — Visit the staging widget over HTTPS, confirm the HTTP redirect and watch incremental SSE through Nginx. A disallowed host fails.

**Verify** — Run pytest HTTP/TLS checks through Nginx for redirect, headers, allowed hosts, client-IP trust, oversized upload rejection, static assets and incremental SSE delivery including disconnect/reconnect. Verify internal ports are not externally reachable in the test deployment.

### P12-I03 — Implement: Backups, recovery, secrets and observability

Configure secret injection, log retention, structured service logs, database/object-storage backups, restore runbooks, container/image update strategy, monitoring and alerting. Define RPO/RTO and explicitly test that backup/restore includes checkpoint-authoritative conversations, credit ledger, embeddings and uploaded files. Keep backup credentials separate from application credentials.

**Try it** — Restore an isolated backup, reopen a conversation and reconcile credits and source records. Record measured recovery time and data loss against targets.

**Verify** — Use pytest integration checks and documented restore drills to verify backup integrity, restored conversation history, credits, document references, retention cleanup and service readiness. Simulate worker/process interruption and confirm idempotent recovery; check no secrets leak into logs or artifacts.

### P12-I04 — Implement: Load, resilience, security and cost budgets

Benchmark concurrent widget sessions, Nginx streaming connections, PostgreSQL/pgvector filtering, checkpoint growth, Celery worker throughput, and credit-reservation contention. Review CSRF/CSP, cross-tenant access, prompt injection, upload safety and data deletion. Establish measurable performance and budget thresholds before public launch.

**Try it** — Run the agreed load and interruption scenario. Compare latency, errors, resource use and cost with approved limits and call out every failed gate.

**Verify** — Run pytest security/integration suites plus dedicated load tooling for realistic concurrency. Verify tenant isolation, rate limits, credit accounting, graceful failure, bounded resource use and no streaming proxy buffering. Record latency/cost and recovery evidence.

### P12-I05 — Implement: Release readiness and operational handoff

Complete production runbooks, health/alert dashboard, environment checklist, migration and rollback playbook, incident response, privacy review, paid-launch payment gate and acceptance checklist. Validate all core journeys through Nginx and document known operational limitations of single-host Compose.

**Try it** — Rehearse release and rollback from the runbook. Record a go or no-go decision with evidence for each gate and an owner for each blocker.

**Verify** — Run all pytest suites, Playwright browser tests, retrieval-quality evaluations, staging deployment smoke tests, TLS/SSE verification and full backup/restore rehearsal. Confirm no paid customer onboarding until live payment integration and webhook verification are complete.

## Required testing architecture

- **Test ownership and discovery:** Group each feature's test modules in `src/chathat/<feature>/tests/<responsibility>/`, mirroring feature responsibilities; keep helpers in the same group and shared fixtures in the nearest applicable `conftest.py`. Add package markers and create groups only when needed. Core infrastructure tests belong in `core/tests/infrastructure/`. The established command `docker compose -f compose.yaml -f compose.dev.yaml exec api python -m pytest -v` must discover every nested suite without special setup or an alternate test trigger.
- **Fast unit tests:** Pure rules, state machines, RBAC policy, RRF, chunking, summary window and credit arithmetic; use pytest parametrization and simple fakes.
- **API tests:** `httpx.AsyncClient` + `ASGITransport`, application dependency overrides and authenticated/unauthenticated sessions; validate HTTP contracts, authorization and response shapes.
- **Database integration:** Isolated disposable PostgreSQL with pgvector and actual Alembic migrations. Verify constraints, transaction rollback, concurrency and tenant filters. Avoid SQLite as a substitute for PostgreSQL behavior.
- **Worker integration:** Add Redis and Celery services to Compose in Phase 05 (and Celery Beat when scheduled jobs are implemented); use a real test worker against isolated DB and object storage adapter; test retries, duplicate delivery and eventual cleanup. Eager-mode tests alone do not validate queue semantics.
- **Graph/model tests:** Deterministic fake model/embedding adapters for branch contracts; actual LangGraph PostgreSQL checkpoint integration tests for restoration, retention, and concurrency.
- **Browser end-to-end:** Playwright plus pytest integration for loader, iframe, HTMX, SSE, tab lifecycle, RTL and mobile behavior.
- **Performance/security:** Explicit pytest markers (`unit`, `integration`, `e2e`, `slow`, `security`) and separate CI jobs; performance baselines and dedicated load tooling for realistic concurrency.

## Docker Compose execution contract

- **Standard development:** First migrate with `docker compose -f compose.yaml -f compose.dev.yaml run --rm --build api python -m alembic upgrade head`. Then start with `docker compose -f compose.yaml -f compose.dev.yaml up --build -d --wait`. Startup seeds shared roles before readiness. Access the application through Nginx.
- **Tests:** Run `docker compose -f compose.yaml -f compose.dev.yaml exec api python -m pytest -v` against isolated databases on `test-db`. Run suites serially. Use isolated Redis resources when required. Never use development or production data.
- **Migrations:** Run Alembic in the application container using a one-off command and explicit environment; production migrations are a controlled deployment step.
- **Production:** `docker compose -f compose.yaml -f compose.prod.yaml ...` with Nginx as sole public HTTP ingress; no source bind mounts or development reload.
- **Network:** Database, Redis, Celery and FastAPI ports stay internal in production. Nginx handles HTTP routing, static assets, TLS and SSE proxy settings.
- **Progressive services:** Nginx/API/PostgreSQL start in Phase 01; Redis/Celery join when ingestion starts; Celery Beat joins when periodic scheduling is implemented.
- **Testing discipline:** Each implementation batch includes pytest coverage of its behavior, including container/network contracts where relevant. Supplementary `docker compose config`, `nginx -t`, and deployment shell checks do not replace pytest.

## Step execution

Prepare a checkpoint with acceptance criteria and an original Git tree. Implement, simplify and test each batch. Demonstrate success and failure, review the actual diff and obtain confirmation. Verify the complete checkpoint independently. Verify the step’s test coverage and demonstrate the phase outcome before advancing. Record verified progress only when authorized.

## Critical dependencies and design checkpoints

- **Before Phase 01:** Ensure Docker Engine with Docker Compose plugin is available. Host Python, PostgreSQL, Redis and Nginx are not prerequisites.
- **Phase 03:** Q059 separates credit accounting from pricing. Build and test accounting with supplied credit amounts. Pricing policy remains OPEN. Obtain explicit approval before using any conversion rule for estimates or actual charges. Keep approved rules configurable and versioned.
- **Phase 05:** Select object storage and ingestion limits before upload. Add Redis/Celery in P05-I02. Confirm embedding dimensions and multilingual suitability before P05-I05.
- **Before Phase 06:** Select managed primary/fallback LLM providers and validate compatible response/usage contracts.
- **At P07-I01, before durable implementation:** Run the LangGraph checkpoint contract spike first. Do not assume checkpoint replay, history storage, or transactions satisfy Q058/Q061 without verification; revise implementation design if tests reveal incompatibility.
- **Before Phase 08:** Define host origin validation, iframe messaging, CSP, tab session restoration and reconnect contracts in executable tests.
- **Before Phase 11:** Confirm merchant eligibility, tax/legal obligations and payment provider; keep manual provisioning available for test environments.
- **Before Phase 12:** Prepare production Compose overrides, Nginx TLS certificates, deployment secrets and backup storage; establish measurable latency, error, RAG-quality, cost, backup and recovery release gates.

## Deliberate sequencing choices

- **Containerized Nginx ingress is introduced before feature endpoints** so development exercises the real reverse-proxy boundary and SSE constraints from the beginning.
- **Tenant isolation precedes documents and conversations** because retrofitting tenant ownership creates expensive security and migration risk.
- **Entitlements and credits precede model calls** because AI operations have real costs and require concurrency-safe reservations from the first production-like flow.
- **Knowledge-base relationships precede ingestion** so canonical documents can be reused correctly from the outset.
- **A minimal stateless RAG graph precedes durable conversation memory** to make retrieval and generation independently testable.
- **Checkpoint contract verification precedes long-thread implementation** because Q058/Q061 demand complete original history in checkpoint authority.
- **Widget streaming follows conversation durability** so reconnect behavior is built on real persisted operation state, not temporary in-memory workarounds.
- **Payment provider integration is late, not billing logic** in accordance with Q060.

## Definition of done for every step

- Record a short manual check with actor, starting page or command, input, action, observable result and failure case. Include persistence and denial evidence where relevant.
- User-facing work is reachable from normal navigation. Verify the rendered workflow in a browser and cover relevant loading, empty, validation, permission and error states.
- Update relevant documentation and assess the navigation index. Record remaining limitations without claiming an unverified outcome.
- The new behavior has a documented input/output/error contract and runs through the established Docker Compose environment.
- Tests demonstrate normal behavior, the main failure path, and tenant/security boundaries where applicable.
- All relevant existing tests remain green; no unrelated regression is accepted.
- Database changes have migrations; operations that can retry are idempotent.
- Secrets are never placed in client assets, test snapshots or logs.
- Code and tests are understandable enough for the developer to explain the execution flow without memorizing implementation details.

## Revision history

| Date | Revision | Change |
|---|---|---|
| 2026-11-08 | 1.1 | Regenerated from latest GitHub specification: Docker Compose for development and production, dedicated Nginx service, containerized pytest/Alembic, production TLS/SSE, backup and deployment tests. Expanded to 106 alternating lessons. |
| 2026-11-11 | 1.2 | Added P01-I07 and P01-T07 before Docker setup to adopt TECH-014. The curriculum now has 108 lessons. |
| 2026-11-22 | 1.3 | Align feature test ownership and lesson paths with responsibility subpackages under each feature's tests directory; preserve the standard container pytest trigger. |
| 2026-12-03 | 1.4 | Specify Authlib for P02-I03 and exercise its callback path against a stubbed Google provider in P02-T03. |
| 2026-12-29 | 1.5 | Replanned Phases 03–12 around demonstrations and paired tests. IDs in these phases now follow this revision. Phases 01 and 02 retain their original IDs. The roadmap expanded to 74 steps. |
| 2026-12-29 | 1.6 | Integrated mandatory tests into each future step and consolidated progress tracking to one row per step. |
