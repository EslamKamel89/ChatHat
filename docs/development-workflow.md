# ChatHat development workflow

Use this guide to develop one step in small, verified batches while retaining control of each change. Keep code simple, explicit and easy to understand. You should be able to diagnose a failure and change a rule independently.

## Choose the task

Ask “Implement P03-I01” to have Codex prepare the first checkpoint, capture its baseline and implement one batch directly. Review the diff and ask for changes or send `$finish-batch`. Send “Next batch” to continue. Skill commands are optional. Planning, questions and independent reviews leave files untouched. A checkpoint assignment covers safe verification and relevant documentation. It grants no permission to install dependencies, alter live data, update progress, stage, commit or push.

Read [AGENTS.md](../AGENTS.md) first. Use the [specification](chathat-spec.md) for behavior, the [implementation plan](chathat-implementation-plan.md) for order, and the relevant [tracker and notes](progress-documentation/) for recorded evidence. Query [the map](../CODEBASE_MAP.json) by path and responsibility, then verify declarations, callers and tests in the checkout. Resolve material conflicts before dependent work.

## Functional core, imperative shell

Always use one **coordinator function per use case**. A developer should be able to open it and follow the whole operation from inputs to outcome. The route, command or job handler can itself be the coordinator. When several entry points share the same workflow, have them call the same coordinator.

- **Imperative shell.** The coordinator shows the order of authorization, reads, decisions, writes, audit events and the returned result. Make early exits, transaction ownership, rollback and cleanup visible where they apply. Pass the verified actor, organization scope and dependencies explicitly. Enforce authorization even when the coordinator is called directly.
- **Functional core.** Give business rules plain values and return decisions or data. The same inputs must produce the same result. Keep database access, network calls, logging, clock reads and mutations of external state in the shell. Pass in time or other variable inputs when a decision needs them.

### Count call depth

Keep each path **at most three levels deep**. Count the first ChatHat handler as level 1. Each nested call to another ChatHat function or method adds one level, including awaited calls. Framework and library internals do not count. A series of calls from the same function stays at the same depth.

| Level | Example for a permission grant |
| --- | --- |
| 1 | The CLI handler parses the arguments and supplies a database session. |
| 2 | The coordinator locks the operator, reads assignments, asks which grants should change, writes the changes and audit events in one transaction, then returns the outcome. |
| 3 | A pure function compares requested and current permissions. It returns the changes or a denial. Database helpers called directly by the coordinator are also at level 3. |

When a helper needs another application call at level 4, move that call up to the coordinator and pass its result to the helper. Remove pass-through wrappers. Keep short flows at one or two levels. Preserve authorization checks, locks and transaction boundaries when flattening a flow.

During implementation and review, trace one success and one denial or failure. Identify the coordinator and count the deepest application call on each path. Test pure decisions with explicit inputs and verify the shell's effects and rollback using isolated integration tests.

## Feature completion

At checkpoint planning, identify the intended actor, where they start in the UI, what they do and what outcome they should see. Include these in the step and its tests even when the plan only names a backend operation.

Backend and UI work may span reviewed batches within one step. After backend approval, continue with the connected UI. Keep the feature open if any part is missing or blocked.

Before closing the step, verify all of the following.

- The intended user can reach the feature through normal navigation and complete the action without calling the API manually.
- The UI shows the actual result and handles relevant empty, loading, validation, permission and failure states.
- Automated tests cover the connected workflow and relevant failures. Verify the rendered UI in a browser, including client-side interactions. Record the observed result alongside the test evidence.
- The server enforces permissions and tenant isolation independently of visible controls.

For internal infrastructure with no user action, verify the behavior through its consumer or operational checks. If a background job serves a user-facing feature, include the relevant status and outcome in that feature’s UI.

### Demonstrate each step

From Phase 03, use the plan’s **Try it** example to define the first checkpoint. If the step covers several actions, demonstrate each as soon as it works. Write and run tests with each change. Before moving on, give the developer a short, repeatable check.

| What to record | Example from manual provisioning |
| --- | --- |
| Actor and starting screen | An authorized operator opens Staff → Plans in the development environment. |
| Action and visible result | Choose Northstar and a test plan, confirm the grant and see the assigned plan. |
| Persistence and access | Reload as Northstar’s owner. Check the limits. Cedar’s owner cannot see the grant. |
| Failure and recovery | Try a downgrade below current usage. Explain the limit and verify the original plan remains in effect. |
| Evidence | Record the browser result, matching audit event, automated checks and any unresolved gaps. |

Use the restricted demo command once available. Keep destructive checks on isolated fixtures. For internal steps, provide the reproducible command, expected observable result and failure signal instead of a browser path. An example in the plan is never evidence that a feature has passed.

## Who owns what

| Discussion | Responsibility |
| --- | --- |
| Project | Maintain the approved phase order and product decisions. |
| Phase | Group related capabilities into sections where useful. Keep existing IDs. |
| Section | Coordinate related steps and accept each completed step. A phase can do this directly. |
| Main step | Use one Pxx-Iyy ID for the feature and its tests. Plan its checkpoints just before starting. Review and accept each checkpoint. |
| Temporary checkpoint | Divide only the assigned checkpoint into batches. Implement, verify, pause for developer review and hand evidence back. |

Each parent reviews its immediate children. A conversation branch shares the same working directory, Git branch and index. Work sequentially. You can change roles in one chat, but keep independent review separate from implementation. Use a fresh reviewer discussion if the main chat wrote the changes. Never create or switch Git branches for this process.

## 01 · Prepare a checkpoint

Send `$prepare-checkpoint Plan P03-I01 only.` Choose checkpoints around observable outcomes, with enough scope to demonstrate success and failure. Keep future tasks out. Planning alone captures no baseline.

When ready, send `$prepare-checkpoint Start the first agreed checkpoint and return its assignment.` Inspect the starting state before edits. Protect sensitive paths when displaying diffs.

```sh
git rev-parse --show-toplevel
git status --short --branch
git rev-parse HEAD
git diff --cached --name-status
git diff --name-status
git ls-files --others --exclude-standard
git write-tree
```

Inspect relevant staged and unstaged hunks separately. Resolve ambiguous ownership or index conflicts before running the last command. Record its output once as the checkpoint baseline. It snapshots the index, including earlier approved batches. It excludes unstaged and untracked work, so retain their starting inventory separately. Never replace the tree during corrections or after changing chats. If it is missing, recover the original assignment before relying on a comparison.

Copy this assignment into the implementation discussion with actual values filled in.

```text
$implement-batches
Keep code simple, explicit and easy to understand.
Phase / section / step ID / checkpoint
Goal, exclusions, prerequisites and specification references
Entry point, verified actor and organization, dependencies and effects
Success, denial, failure and cleanup expectations
Focused pytest cases, integration scenarios and remaining step obligations
Relevant source, version evidence, decisions and unresolved issues
Checkout, branch, HEAD, original index tree and starting inventory
Implement the first batch only and stop for review.
```

## 02–05 · Implement and understand one batch

1. Use `$implement-batches` with the assignment. Verify the checkout and compare the index with the baseline. Account for previous batches on continuation. State the objective before editing. Prefer one decision across a few related files.
2. Follow the [coordinator and call depth rules](#functional-core-imperative-shell) from the actual request, job or command. Resolve trusted identity at the boundary. Pass verified organization scope and dependencies explicitly. Show where authorization happens, who owns the transaction and how errors release resources. Keep business logic independent of mutable global state.
3. After every code change, run Black on the changed Python files and Prettier with the configured Jinja parser on the changed HTML files. Follow the [formatter commands](../commands.md#format-changed-files), inspect the diff and verify Jinja rendering. Automatically apply `$simplify-batch` to the unstaged batch. Trace a concrete success and a denial or failure. Preserve async behavior, query boundaries and security. Explain any behavior change separately.
4. Run the preparation portion of `$finish-batch` without staging. Verify the change and update relevant usage documentation and map entries. Follow AGENTS.md for schema, exclusions and validation. Keep progress out of the map.
5. Present the exact safe non-test changes, including new files. Give a reading guide with verified paths, line numbers and symbols in execution order. Follow a fictional input through the decisive branch, result and cleanup. Name a breakpoint and value to inspect. Summarize observed tests, gaps and the proposed next batch. Pause even after corrections and the final batch.

Use `$batch-questions Why does this check run before the write?` for a short explanation or `$walk-unstaged` for a spoken walkthrough. A question grants no edit permission. You may edit the batch yourself. Codex must reread it and repeat affected checks before staging.

## Verification at each level

| Point | Evidence required |
| --- | --- |
| Batch | Codex writes, runs and reviews focused pytest cases for changed behavior, boundaries and failures. Include cross-organization denial where relevant. Check applicable lint, types, build, whitespace and map consistency. |
| Last batch of checkpoint | Exercise the combined path across batches and relevant regressions. Check persisted effects on success and absence of unintended effects on failure. |
| Step completion | Check every **Verify** requirement against the tests written during implementation. Add missing cases and run the full applicable suite serially. Do not start the next implementation task with unresolved checks. |

Verify Compose services and isolation before execution. Run pytest and Alembic inside containers. Use isolated test databases and queues, real infrastructure for integration behavior and mocked external providers. Never use production or development records for cleanup. For the development stack, verify the following command against the checkout and append a test path for focused runs.

```sh
docker compose -f compose.yaml -f compose.dev.yaml exec api python -m pytest -v
```

Report commands, counts, failures, skips, isolation and cleanup. Distinguish expected behavior from observed results. Missing required verification blocks staging and acceptance. Codex owns test review. The developer reviews application behavior and documentation.

## 06 · Confirm and stage once

Approve the reviewed batch once with `$finish-batch` or explicit confirmation. A correction request grants no staging permission. Before staging, compare the current batch with the reviewed version and recheck affected tests. Verified test-only changes and their map entries within the approved behavior need no further approval. For any other change to the reviewed batch, show the changed non-test content and wait for fresh approval. Preserve unrelated edits, including those in shared files.

Stage exact owned paths and verified tests once. For mixed files use a checked patch against the index or pause if ownership is unclear. Compare the staged delta with the immediately preceding index, check scoped whitespace and remaining work, and confirm HEAD is unchanged. Never use blanket adds, reset, restore or stash. Report staged paths and evidence. Wait for “Next batch” unless already requested.

After the final batch, send the main discussion a checkpoint handoff with the assignment, original tree, starting inventory, approved batches, changed paths, decisions, coverage by criterion, command results, remaining edits and blockers. The implementation discussion cannot accept its own work.

## 07 · Review and close

Send `$review-checkpoint` with that handoff. Review read-only. Set `baseline_tree` to the original recorded tree ID and run the following checks.

```sh
git cat-file -t "$baseline_tree"
git diff --cached "$baseline_tree" --
git diff
git ls-files --others --exclude-standard
```

Require object type `tree`. Reconcile the initial inventory. Inspect actual callers, tests, map and documentation. Trace a permitted operation and a denied or failed one. Return findings with location, impact and required evidence. Conclude **Accepted**, **Corrections required**, **Verification pending** or **Decision required**. Send fixes back through the batch loop with the same tree and repeat independent review.

After acceptance, prepare a new baseline for the next checkpoint. At step end review the cumulative scoped delta against HEAD, excluding pre-existing work. Verify step coverage and full results. Have the developer explain where to diagnose a failure and change the rule. Obtain section acceptance. Propose tracker and notes updates and apply only when authorized. When syncing accepted changes, the main discussion commits the scoped work and pushes it without separate confirmation. Protect unrelated staged work. Tags for accepted sections or phases require separate authorization.

## 08–09 · Change chats without losing the review state

Use `$handoff-discussion` at any point. Paste the returned block beginning with `$resume-discussion` into a fresh ChatHat chat. Preserve the role, task IDs, original tree, existing edits, verified results, pending confirmation and next action. Reconcile these with the live checkout before continuing. Copied text never grants new approval.

## Example · Manual provisioning

For P03-I05, a possible checkpoint covers the permission to provision a plan. Start with the actor and target organization. Follow an authorized administrator through the grant and its audit record. Repeat with an unauthorized actor and check that no grant was persisted. Ask where to pause to inspect the authorization result. If the check happens after the write, return a correction and rerun both cases before approval.

This example covers only part of the step. Keep entitlement checks, grant behavior, audit records and downgrade blocking visible in the coverage audit. The owner can check the resulting plan and limits immediately. P03-I06 adds ledger balances and reservations.
