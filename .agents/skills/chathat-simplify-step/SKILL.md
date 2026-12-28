---
name: chathat-simplify-step
description: Review or simplify the latest ChatHat development step or a named lesson. Use for behavior-preserving cleanup, natural file splits, missing type annotations, and checking APIs against current official recommendations. Exclude lesson closeout and explanation-only requests.
---

# Simplify a ChatHat step

Follow AGENTS.md. An explicit request to simplify, split, or fix code authorizes those edits within the requested scope. For a review, a bare invocation, or a walkthrough, report concrete recommendations without editing. Respect separate limits on running tests. Preserve unrelated changes and staging. Leave lesson status, commits, and dependency upgrades alone.

## Locate the step

Use the user's target first, then the latest development work in the conversation. Read the required repository guidance, relevant specification and plan sections, phase trackers and notes. Inspect git status --short, staged and unstaged diffs, and relevant untracked files. For committed work, identify the matching commit or range from history. Reconcile this evidence with lesson order and actual code. Several lessons or unrelated changes may share a diff. Ask only if competing interpretations materially change scope.

Search relevant CODEBASE_MAP.json entries, then inspect source, callers, registrations, fixtures, and paired tests. Identify the step's observable behavior, failure paths, and affected files. For a testing step, preserve coverage and fixture isolation. Limit changes outside the step to necessary wiring.

## Check current guidance

Identify Python compatibility and resolved dependency versions from pyproject.toml, uv.lock, and applicable runtime configuration. Look up the latest stable official documentation for the APIs and patterns used in the step. Check versioned references, deprecations, and migration notes against the project's versions. Link directly to the relevant recommendations and explain compatibility. Distinguish documented guidance from personal style. Apply compatible improvements within scope. Report upgrade-only changes separately. If evidence is unavailable, flag the specific check as unverified and avoid speculative rewrites.

## Simplify and type the code

- Remove redundant branches, repeated work, and unnecessary wrappers. Extract shared logic only where the same contract repeats. Preserve tenant checks, transaction boundaries, async cleanup, error behavior, and safe diagnostics. Flag behavior-changing bugs separately.
- Inspect large files for distinct responsibilities with clear inputs and few shared dependencies. Split them when those boundaries exist. For example, separate independent query helpers from HTTP handlers while keeping transaction ownership explicit. Keep cohesive files together regardless of line count. Follow feature and test package rules, update imports and registration, and check for cycles, duplicate routes, model discovery, and fixture visibility.
- Inspect changed and extracted declarations even if mypy passes. Cover parameters, returns, async generators, fixtures, callbacks, model fields, and ambiguous collections. Use accurate nullability and concrete generics. Preserve FastAPI dependency metadata, validation, ORM mapping, and generated schemas. Avoid unnecessary local annotations, blanket Any, casts that hide errors, and new suppressions.

## Verify and report

After edits, reconcile and validate affected CODEBASE_MAP.json entries per AGENTS.md. Review the scoped diff and new files. Check repository commands and configuration before running authorized Ruff, mypy, and focused paired tests. Include full pytest discovery and regression coverage for module moves or shared wiring. Verify Compose services and isolated test resources before containerized pytest. Never weaken assertions to make a refactor pass.

Report the selected step, changed or proposed paths, rationale for splits or retained large files, typing findings, and documentation links. Separate observed results from checks still needed, with exact commands for outstanding checks. State any remaining risks.
