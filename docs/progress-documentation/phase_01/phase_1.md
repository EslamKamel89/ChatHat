# Phase 01 — Containerized Application Foundation: Progress Tracker

> **Source of truth:** [Implementation plan](../../chathat-implementation-plan.md), Phase 01.\
> **Specification:** [ChatHat specification](../../chathat-spec.md), section 24 (Docker Compose and Nginx).\
> **Progress:** 13 / 14 lessons completed (92.9%), 1 skipped by request.\
> **Last reviewed:** 2026-11-22.

## Lesson progress

Record completed work after verification and link the relevant evidence. For a user-approved skip, link the decision and leave the completion date blank.

| Lesson | Type | Lesson name | Status | Date completed | Commit / evidence | Notes |
|---|---|---|---|---|---|---|
| P01-I01 | Implement | FastAPI package and application factory | Completed | 2026-11-10 | [Smoke check and implementation index](phase_1_notes.md#verification) | Verified HTTP 200 and 503, lifespan, and factory isolation. |
| P01-T01 | Test | FastAPI package and application factory | Completed | 2026-11-10 | [pytest result](phase_1_notes.md#p01-t01--test-the-fastapi-package-and-application-factory) | 5 passed in 0.26s in the user's local run. |
| P01-I07 | Implement | Organize the application foundation by feature | Completed | 2026-11-14 | [Refactor review and pytest evidence](phase_1_notes.md#p01-i07--organize-the-application-foundation-by-feature) | Core owns routes, lifecycle, and tests. Layout differences recorded in notes. |
| P01-T07 | Test | Verify feature-local test discovery and core behavior | Completed | 2026-11-14 | [Discovery, pytest, and HTTP evidence](phase_1_notes.md#p01-t07--verify-feature-local-test-discovery-and-core-behavior) | Both suites pass all five tests. Uvicorn health returns HTTP 200. |
| P01-I02 | Implement | Dockerfile and development Compose foundation | Completed | 2026-11-15 | [Container implementation and pytest evidence](phase_1_notes.md#p01-i02--dockerfile-and-development-compose-foundation) | Five tests pass inside the API container. Uses Compose default network. |
| P01-T02 | Test | Dockerized FastAPI and Compose configuration | Completed | 2026-11-15 | [Container test evidence](phase_1_notes.md#p01-t02--implementation-and-verification) | Eight tests pass with standard container pytest. Source YAML coverage and review checks recorded. |
| P01-I03 | Implement | Nginx Compose service and internal routing | Completed | 2026-11-15 | [Diff review and supplied runtime evidence](phase_1_notes.md#p01-i03--nginx-compose-service-and-internal-routing) | Nginx health/static/404 routing verified; eight regression tests pass. Dedicated proxy tests follow in P01-T03. |
| P01-T03 | Test | Nginx proxy and network isolation | Completed | 2026-11-17 | [Scope decision and container pytest evidence](phase_1_notes.md#p01-t03--nginx-proxy-and-network-isolation) | 12 passed in 1.22s. Completed within the user-approved no-special-setup scope; SSE and production/database checks explicitly deferred. |
| P01-I04 | Implement | Typed settings and environment boundaries | Completed | 2026-11-17 | [Configuration review and regression evidence](phase_1_notes.md#p01-i04--typed-settings-and-environment-boundaries) | Config validation, secret masking/exclusion, typed AppState, and dependency wiring reviewed; 12 regression tests pass. Dedicated coverage follows in T04. |
| P01-T04 | Test | Configuration and secret safety | Completed | 2026-11-17 | [Test review and supplied container evidence](phase_1_notes.md#p01-t04--configuration-and-secret-safety) | 29 passed in 1.39s; 17 configuration cases cover precedence, validation, secret safety, app isolation, and dependency overrides. |
| P01-I05 | Implement | PostgreSQL/pgvector, SQLModel and Alembic | Completed | 2026-11-19 | [Diff review and supplied migration/query/pytest evidence](phase_1_notes.md#p01-i05--postgresqlpgvector-sqlmodel-and-alembic) | Async resources, isolated test service, and first migration reviewed; pgvector 0.8.7 query and 29 regression tests pass. Restart and lifecycle coverage follow in T05. |
| P01-T05 | Test | PostgreSQL persistence and migration lifecycle | Completed | 2026-11-22 | [Review and verified 48-pass restart evidence](phase_1_notes.md#p01-t05--postgresql-persistence-and-migration-lifecycle) | 48 tests pass through the standard command, including real test-container restart persistence; no acceptance deferral. |
| P01-I06 | Implement | Containerized developer commands and CI | Completed | 2026-11-22 | [Checkout review and GitHub Actions evidence](phase_1_notes.md#p01-i06--containerized-developer-commands-and-ci) | Containerized commands documented, static checks pass, and CI reports 48 passing tests with diagnostics uploaded. |
| P01-T06 | Test | Fresh-checkout reproducibility and CI contract | Skipped | — | [User decision and existing CI evidence](phase_1_notes.md#p01-t06--fresh-checkout-reproducibility-and-ci-contract) | User waived the separate CI verification lesson. The successful P01-I06 run remains on record. |

**Status values:** `Not started`, `In progress`, `Blocked`, `Completed`, `Skipped`. A lesson is **Completed** only when its acceptance checks pass. A completed testing lesson also requires passing pytest results. A skipped lesson stays in the progress denominator.

## Completion rules

These rules apply only to authorized updates. Follow the [development workflow](../../development-workflow.md) and obtain explicit developer authorization before editing this tracker or its phase notes.

1. Follow the listed order: each implementation lesson (`Ixx`) is immediately followed by its matching pytest lesson (`Txx`). Do not begin the next implementation lesson until the preceding test lesson passes.
2. Propose status changes when work starts, finishes, becomes blocked, or is skipped at the user’s request. P01-T06 is the user-approved exception to the sequence rule above.
3. When completed, add the date and a commit/PR link or reproducible command and test result under **Commit / evidence**. Never mark lessons completed solely because they are planned.
4. Calculate progress as **completed rows / 14** and keep the summary above synchronized with the table.
5. Preserve previous outcomes or important decisions in the notes/history below if a lesson is reopened.

## Phase exit checklist

- [x] Nginx routes requests to FastAPI through Docker Compose.
- [ ] Development FastAPI source changes reload inside its container.
- [x] PostgreSQL/pgvector persists data and passes migrations.
- [x] Isolated pytest runs inside containers without touching development or production databases.
- [ ] Containerized developer commands and CI checks are reproducible from a fresh checkout.
- [ ] All 14 lesson rows are marked **Completed** with verification evidence.

## Progress notes and blockers

_Add dated entries here when a decision, failure, or deviation affects Phase 01._
