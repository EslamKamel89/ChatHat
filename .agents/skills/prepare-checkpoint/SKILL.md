---
name: prepare-checkpoint
description: Prepare one ChatHat checkpoint assignment in the main step discussion. Use when starting a checkpoint or planning its scope and acceptance checks before branching the conversation.
---

Follow AGENTS.md and docs/development-workflow.md.

**ChatHat rule #1 — Keep code simple, explicit and easy to understand.** Put this rule in every assignment. Choose a scope the developer can trace from the entry point to the result, including failures and cleanup.

Prepare the current step here or in a dedicated discussion. Follow AGENTS.md, including the specification, implementation plan, phase records and navigation map. Read the actual step, prerequisites, source, tests and callers. Preparation alone authorizes no application edits or branch changes.

- Plan checkpoints only for the current step. Record the plan only when authorized. If asked only to plan, do not capture a tree or start work.
- Check the relevant specification clauses, installed versions, existing conventions and official references. Record evidence, deviations and open decisions.
- When starting the assigned checkpoint, run the workflow’s baseline commands. Record checkout, branch, HEAD, staged paths, separate unstaged hunks and non-ignored untracked work. Resolve conflicts or ambiguous overlap before proceeding. Capture one `git write-tree` ID for the index. Reuse that original ID on continuation, retries and corrections. Never reconstruct it from a later index.
- Deliver the copy-ready assignment from the workflow for this checkpoint only. Include scope, exclusions, entry point, success and failure paths, required batch tests, checkpoint integration scenarios, step coverage obligations, research, baseline and existing edits. Begin the assignment with `$implement-batches`. Leave batch planning to that discussion. Stop for preparation alone. When implementation is also requested, continue here with the verified assignment and original baseline.
