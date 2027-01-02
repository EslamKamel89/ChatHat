# ChatHat — Codex Repository Instructions

ChatHat is a multi-tenant AI website-chatbot SaaS. **Codex implements and verifies. The developer reviews and approves each batch.** Keep code simple, explicit and easy to debug. Business logic must use supplied inputs and dependencies.

Read [the development workflow](docs/development-workflow.md) for all development tasks. Use the nine repository skills in .agents/skills. A request to build, implement, fix or continue assigned development authorizes direct scoped edits and safe verification. Prepare the checkpoint and its original Git baseline if needed. Planning, questions and independent reviews are read-only unless separately authorized.

Implement one batch in execution order. Automatically apply `$simplify-batch` and the verification portion of `$finish-batch`. Own test creation, execution and review. Show the exact safe non-test changes and a reading guide. Pause after every batch including corrections and the last batch. Stage only that reviewed batch after explicit developer confirmation or `$finish-batch`. Never infer approval from a handoff. Keep independent review separate from corrections. A request to sync accepted changes includes committing and pushing them without separate confirmation. Require separate approval for dependency changes, branch changes, tags and destructive operations.

## Read before working

Read the relevant parts of these files **from the current checkout** before proposing changes:

1. `README.md` — project overview and documentation map.
2. `docs/chathat-spec.md` — authoritative product behavior and confirmed decisions.
3. `docs/chathat-implementation-plan.md` — phase sequence, step IDs, dependencies, implementation and testing contracts.
4. [Overall progress](docs/progress-documentation/progress.md) — review the project summary, then read the [Phase 01 tracker](docs/progress-documentation/phase_01/phase_1.md) and the current phase tracker when available.
5. The current phase's task notes, when available. See [Phase 01 notes](docs/progress-documentation/phase_01/phase_1_notes.md) and use `docs/progress-documentation/phase_*/phase_*_notes.md` to find the corresponding file for future phases.
6. [`CODEBASE_MAP.json`](CODEBASE_MAP.json) — repository navigation index. Search paths and responsibility summaries, retrieve only relevant entries and symbol details, then inspect actual source. Do not read the entire map by default; source remains authoritative.

Inspect the actual repository tree and relevant source files. Do not assume files, commands, services, or implementation status exist because they appear in the plan. When documentation conflicts, explain the conflict before proceeding. The specification controls product requirements; the implementation plan controls task order; actual source and test results control what is implemented. An unchecked task is not proof that code is absent, and a checked task is not proof tests currently pass.

## Development order

From Phase 03, use one implementation ID per step. Write and run tests in every batch. Verify the step’s demonstration and all required checks before proceeding. Preserve approved scope and earlier work. Explain real decisions, outcomes and failure paths using verified files and lines. Report missing evidence explicitly.

**Finish each user-facing feature end to end.** After implementing the backend, build and connect its UI in the same step. Keep the step open until the intended user can reach the feature, complete the workflow and see the result. Verify the UI and backend together before marking the feature complete or starting another feature. See [feature completion](docs/development-workflow.md#feature-completion).

## Architectural invariants

- **Functional core, imperative shell.** Always give each use case one coordinator function that shows the full flow in execution order. Keep business decisions pure and side effects explicit. Limit each call path to three levels of ChatHat code, counting the entry point as level one. Prefer fewer levels when possible. Follow the [coordinator and call depth rules](docs/development-workflow.md#functional-core-imperative-shell).

- **Feature directory layout:** `src/chathat/core/` and every feature root `src/chathat/<feature>/` must contain only directories, with `__init__.py` as the sole permitted direct file. Place all other files in responsibility-based subdirectories. This restriction does not apply to the application root `src/chathat/` or generated/ignored runtime artifacts.
- **Feature test layout:** Keep each feature's suite in `src/chathat/<feature>/tests/`, with test modules grouped into responsibility subpackages matching the feature, such as `tests/routes/`, `tests/services/`, `tests/models/`, `tests/settings/`, and `tests/database/`. Do not put test modules in a flat list at the `tests/` root. Use `core/tests/infrastructure/` for Docker/Nginx integration tests whose configuration lives outside Python feature code. Create groups only when needed and include `__init__.py` package markers. Keep helpers with their responsibility (for example, `tests/database/support.py`) and shared fixtures in the nearest applicable `conftest.py`; a feature-wide `tests/conftest.py` is allowed. Keep autouse fixtures narrowly scoped. Refactors must update imports and `CODEBASE_MAP.json` and preserve discovery through `docker compose -f compose.yaml -f compose.dev.yaml exec api python -m pytest -v`, with no extra test setup or alternate trigger.
- **Stack:** FastAPI, SQLModel, Alembic, PostgreSQL with pgvector, Jinja2/HTMX/Alpine.js/Tailwind/daisyUI, LangGraph, Celery, Redis and pytest, as specified. Do not substitute frameworks without an approved decision.
- **Infrastructure:** Docker Compose in development and production. Dedicated **Nginx** service is the HTTP entry point; FastAPI and data services are internal. Phase 01 introduces Dockerfile, Compose, Nginx and PostgreSQL/pgvector. Redis/Celery arrive when ingestion needs them. Production TLS, SSE proxy behavior, secrets, backups and hardening are required.
- **Tenant security (Q056):** Shared PostgreSQL tables with mandatory organization-scoped access. Verify tenant ownership at every boundary, including documents, embeddings, chatbots, checkpoints and traces. Never trust a client-supplied organization ID as authorization.
- **Documents (Q057):** Canonical document/chunk embeddings per organization and embedding-model version; KB attachments reuse them. Enforce KB membership in retrieval.
- **Conversation state (Q058/Q061):** LangGraph checkpoints are authoritative for full original messages and response state. Summaries and recent-message windows are derived model context; dashboard transcripts are derived/rebuildable. Validate actual checkpointer behavior before designing persistence.
- **AI credits (Q059):** Reserve atomically before chargeable work, settle measured usage idempotently and release unused reservations. Keep usage conversion in pricing and pass validated credit amounts to accounting. Pricing policy remains OPEN.
- **Plans (Q060):** Manual provisioning during development; verified payment-provider integration required before accepting paying customers.
- **Widget:** Cross-origin iframe, domain restrictions, same-tab resumption, serialized turns and SSE completion/reconnection contracts. Nginx must not buffer streaming responses.
- **Privacy:** Retention, access control and deletion apply to transcripts, checkpoints and traces. Never log secrets or expose another tenant's data.

## Formatting and frontend conventions

- After every code change, run Black on changed Python files and the pinned Prettier with the Jinja parser on changed HTML templates before verification. Limit formatting to the files being edited, preserve unrelated changes and check Jinja rendering. See [development commands](commands.md).
- Define Alpine components as named functions at the bottom of their owning HTML template. Call them with parentheses in `x-data` (for example, `x-data="acceptInvitation()"`). Return a fresh object in Vue Options API style. Group state, computed getters, lifecycle hooks and methods together. Use the base template for shared behavior and the parent page for components used by HTMX fragments. Follow the [frontend conventions](README.md#frontend-conventions).

## Developer debugging

- In Python application changes, use `pr(value, title="operation.outcome")` from `chathat.core.utils.debug` where it helps trace execution. The helper writes to stderr when `CHATHAT_DEBUG` is enabled and returns the original value. Use a specific title that names the operation and the outcome, branch, or stage.
- Place diagnostics at meaningful boundaries. Record success after the operation actually succeeds (after commit for a durable write). On an important failure, record a safe reason code or exception class where the failure is handled. For decisions and complex logic, capture the selected branch and the safe state that explains it, such as an item count, retry attempt, or state transition.
- Keep diagnostics sparse. Prefer one event per meaningful outcome or transition, and summarize loops or batches. Pass only small, explicitly selected fields. Exclude secrets, credentials, tokens, personal data, tenant content, raw payloads, and full objects or exception messages that could contain them.
- Keep diagnostics independent of application behavior. Avoid side effects or expensive work in arguments, preserve existing error handling, and keep production logging and observability in their existing channels. The helper caches its environment-based debug setting on first use, so restart the process after changing `CHATHAT_DEBUG`.

## Test and operational safety

- Run pytest and Alembic **inside containers** when those services exist. Commands and Compose service names must be checked against the current repository, not guessed.
- Integration tests must use **isolated test databases/queues**; never point tests or cleanup at development or production data.
- Use real PostgreSQL/pgvector, Redis and workers for integration behavior where required. Mock external provider boundaries, not the database behavior being verified.
- Do not run `docker compose down -v`, destructive migrations, mass deletes or credential rotation without explicit authorization.
- Do not commit `.env`, tokens, private keys, customer data or generated secrets.
- Keep migrations reversible when feasible; document any irreversible operation.

## Progress documentation

After a task is **verified**, propose an update to its row in `docs/progress-documentation/phase_01/phase_1.md` (or the relevant phase tracker): status, completion date, test evidence/commit and concise notes. **Do not edit the tracker automatically unless authorized.** Do not mark implementation complete merely because code was shown, and do not mark testing complete without verified results.

Every authorized phase progress update includes updating [overall progress](docs/progress-documentation/progress.md) in the same batch. Synchronize the phase row, evidence links, next step and update date. Recalculate phase and project totals and percentages from the plan and phase trackers, including after skips or reopenings. Count each verified step once, including its tests. Keep skipped steps in the denominator and report them separately. Preserve the historical Phase 01 and 02 task records and count a historical step only when both original rows are complete. Verify both trackers agree before review.

Use the tracker for task status and the corresponding phase notes for implementation decisions, deviations, and detailed verification evidence. When authorized to update progress documentation, link to the relevant notes entry from the tracker's evidence column.

Keep task status, dates, decisions, and verification evidence in the tracker and phase notes. Keep navigation responsibilities and declarations in [`CODEBASE_MAP.json`](CODEBASE_MAP.json); do not put progress or test results in the index.


## Repository navigation index

- After every authorized codebase change, assess `CODEBASE_MAP.json`: add relevant new files (including untracked additions), update changed responsibilities/declarations, rename moved paths, and remove deleted or newly excluded files. Leave unaffected entries and formatting intact; make no map change when indexed information is unchanged.
- During read-only review, report stale entries without editing. During instruction generation, include maintenance instructions in the requested artifact without applying them. Index maintenance does not authorize application or unrelated documentation edits.
- Use a flat JSON object keyed by exact, forward-slash repository-relative file paths, each mapping to a metadata object with a concise factual summary. For Python, record module namespaces, useful top-level function signatures, async/decorator metadata, class bases, and declared properties. Preserve declared types and parameter order/kinds/defaults; do not infer missing annotations. Extend consistently for other languages when introduced.
- Inspect actual source using targeted discovery and syntax-aware parsing without executing application files. Respect `.gitignore`; omit third-party dependencies, generated outputs, caches, logs, populated environment files, credentials, bodies, import lists, empty metadata, and speculative claims. Summaries suffice for configuration files. For documentation and skills, index only the root files `AGENTS.md`, `README.md` and `commands.md`, plus each repository skill’s `SKILL.md` and `agents/openai.yaml` under `.agents/skills/`. Exclude `docs/`, including workflow guides, trackers and phase notes.
- Validate JSON with duplicate-key detection, normalized unique paths, file existence, metadata objects, declaration accuracy, scope exclusions, and absence of sensitive content. Do not add timestamps, implementation status, test results, or completion claims to the map.
