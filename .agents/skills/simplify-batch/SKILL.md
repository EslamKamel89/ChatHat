---
name: simplify-batch
description: Simplify the latest unstaged ChatHat implementation batch in place. Use after each batch or correction to improve Python, SQLModel queries and readability without changing behavior. Use in any conversation when requested or during implementation.
---

Follow AGENTS.md and docs/development-workflow.md.

**ChatHat rule #1 — Keep code simple, explicit and easy to understand.** Prefer a few extra readable lines over a clever shortcut. Remove indirection only when the result is easier to trace and preserves behavior, authorization and isolation.

Apply to the requested change, defaulting to the current batch. Follow AGENTS.md and the active decisions. Identify the last batch from its assignment, reading guide or handoff and verify it against the checkout. Compare `git diff --name-status`, `git diff --cached --name-status` and `git ls-files --others --exclude-standard`. Inspect scoped unstaged hunks against the index and relevant new files. Preserve earlier staged work, manual changes and unrelated hunks. If ownership is unclear, ask for the specific missing boundary.

Trace a realistic input through callers and tests. Verify relevant installed versions and API contracts. Report gaps. No dependency upgrades.

- Prefer plain Python functions with descriptive names, typed inputs and returns, accurate null handling and direct control flow. Remove redundant branches and needless wrappers. Keep related behavior together. Split files only for a clear responsibility that makes the call path easier to follow.
- Keep FastAPI, dependency injection, CLI and job boundaries thin. Business logic takes explicit inputs and injected collaborators. Avoid global user or tenant helpers, mutable singletons and default connection switching. Preserve direct-call authorization, local actor checks, session isolation and cleanup on exceptions.
- Read each query as a question. Keep connection ownership, predicates, joins and ordering visible. Preserve bindings, null and duplicate behavior, pagination, transaction scope, locks, audit semantics and retry safety. Avoid per-row queries or unbounded loads.
- Preserve Python annotations, async behavior, session ownership and exception handling. Report behavior defects separately.

Inspect the resulting diff. Update affected map entries, lint and format changed Python per AGENTS.md and run relevant focused checks within the guarded environment rules. Report changes, tradeoffs, verified reading order, checks and gaps or state that no simplification was worthwhile. When embedded in a batch, return these details to the single combined reading guide. Leave the index untouched. Never commit or advance.
