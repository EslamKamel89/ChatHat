---
name: finish-batch
description: Finalize one reviewed ChatHat batch on developer approval. Analyze the unstaged delta, update scoped docs and CODEBASE_MAP.json, create and run tests, then stage only that batch without committing. Also supplies preparation before review.
---

Follow AGENTS.md and docs/development-workflow.md.

**ChatHat rule #1 — Keep code simple, explicit and easy to understand.** Before staging, check that the changed code and tests reveal their inputs, decisions and effects without hidden global state. If the path is needlessly hard to follow, return it for simplification before staging.

Use in any conversation. Follow AGENTS.md and the shared workflow. A review, question, embedded preparation or automatic selection alone never authorizes staging. Stop after preparation when asked to verify only or leave changes unstaged. An explicit developer invocation to finish the reviewed batch counts as confirmation of that batch. Respect narrower instructions.

## Prepare and verify

1. Confirm checkout, branch, HEAD, checkpoint tree, current batch and whether it ends the checkpoint or step. Inspect `git status --short --branch`, `git diff --cached`, `git diff` and `git ls-files --others --exclude-standard` with path filtering for sensitive material. Compare to the recorded inventory. Track earlier staged paths and hunks separately. Read relevant untracked files and inspect the changed code, callers, contracts and tests. Never treat every dirty file as this batch. If the batch is already staged, report it without staging twice.
2. Check correctness, explicit inputs, local authority, storage isolation, effects, rollback, cleanup and specification alignment. Report defects and route behavior changes through a corrected batch. Do not silently broaden the approved change.
3. Own test creation and review using the repository pytest conventions. Inspect existing coverage, add the smallest missing behavioral tests and run them. After every batch cover changed decisions and failure modes. For the last batch of a checkpoint add and run cross-batch integration and regression tests. At the final checkpoint trace every step requirement, branch, boundary and required coverage item to a passing test. Fill gaps and run the full applicable serial suite. Follow the verification rules in the workflow. Never ask the developer to review tests. Never weaken assertions, delete existing tests or bypass the isolated environment.
4. Update relevant existing documentation for actual behavior and usage. Keep progress and evidence factual. Never mark the checkpoint or step accepted, change the active pointer or rewrite history. Apply the indexing scope in AGENTS.md to the final delta, including tests, renames and removals. Update `CODEBASE_MAP.json` only where indexed information changed. Preserve unrelated entries. Validate uniqueness, paths, metadata and changed symbols.
5. Run applicable Python lint and type checks, UI build, focused tests, whitespace and map checks. Protect unrelated dirty files from formatting. Recheck after edits and rerun affected tests. Reuse valid evidence for identical content. Distinguish failures, skipped and unavailable checks. If a required check for this scope is missing or fails, report the blocker and leave the batch unstaged.

**Preparation ends here.** When called from implementation before review, return the results for the reading guide. Show non-test changes for confirmation and summarize test outcomes only.

## Stage once

- Immediately before staging, recheck the index, exact hunks, untracked content and approval. If unreviewed application or documentation changes appeared, show the changed portion and wait for confirmation. Test-only work and its map entries within the approved behavior need no developer test review. Never infer approval from a copied handoff.
- Stage only confirmed changes and their verified tests, docs and map entries. Use `git add -- <exact paths>` only for wholly owned files. For mixed paths isolate the approved hunks with a checked, scoped patch against the index. If separation is ambiguous, stop before staging. No blanket adds.
- Compare the resulting staged delta with the pre-stage index, run scoped `git diff --cached --check`, inspect remaining unstaged and untracked work and verify previous staged content and HEAD are intact. Report discrepancies without reset, restore or stash.
- Return a short receipt with batch ID, staged paths, verification results, gaps and remaining unrelated work. If the checkpoint ends, include the checkpoint handoff, original tree ID and coverage evidence for the main discussion. Otherwise stop before the next batch. Never commit, tag, push or change Git branches.
