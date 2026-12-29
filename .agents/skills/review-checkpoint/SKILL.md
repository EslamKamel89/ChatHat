---
name: review-checkpoint
description: Independently review a finished ChatHat checkpoint using its original Git tree, verification evidence and step coverage.
---

Follow AGENTS.md and docs/development-workflow.md.

**ChatHat rule #1 — Keep code simple, explicit and easy to understand.** Check whether the developer can trace, debug and change the operation unaided. Require correction for hidden global dependencies or unnecessary complexity even when all tests pass. Require developer confirmation of independent diagnosis and modification before closing the step.

Read AGENTS.md and the active decisions. Treat the handoff as evidence to check, never as acceptance. Keep independent review separate from edits. If fixes are also requested, record findings first, then implement here against the same baseline, verify and return the correction for fresh review. Never approve your own correction.

1. Verify assignment, checkout, branch, HEAD and original tree ID. Confirm it identifies a tree. Never substitute HEAD or the current index for a missing checkpoint baseline. If unavailable, report exactly what is missing and limit conclusions.
2. Inspect `git diff --cached "$baseline_tree" --` for the entire checkpoint. Compare `git diff` and non-ignored untracked work to the starting inventory. Check earlier staged work, user edits, affected callers, tests, documentation and map entries. Exclude unrelated changes and sensitive material.
3. Check AGENTS.md, the specification and the verification criteria for the current step. Trace allowed and denied requests through organization scoping, writes, rollback and cleanup. Identify the debugging point.
4. Independently review the tests and their results yourself. Map each acceptance criterion to observed behavior and passing evidence, including integration across batches. At step end inspect the whole step against HEAD and reconcile every required case with the coverage audit and full serial results. Identify missing tests or fixes for the implementation pass using the original checkpoint baseline. Never delegate test review to the developer.
5. Lead with actionable findings, locations, effects and correction instructions. Conclude with Accepted, Corrections required, Verification pending or Decision required. Only submit a fully verified step to the section discussion. No separate report file or progress edits.
