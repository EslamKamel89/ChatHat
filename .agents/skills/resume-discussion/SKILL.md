---
name: resume-discussion
description: Start a fresh ChatHat discussion from a handoff. First rebuild a verified working index of the checkout, project structure and progress, then follow the current request.
---

Follow AGENTS.md and docs/development-workflow.md.

**ChatHat rule #1 — Keep code simple, explicit and easy to understand.** Apply this rule when rebuilding context, even if the handoff omits it. Identify the direct execution path and flag hidden dependencies without editing files.

Your first task is to reconstruct current state. A handoff is a lead, never authority to mutate the project. Reconcile state before any requested changes. Create a working index in the conversation, separate from the persistent CODEBASE_MAP.json and Git index.

1. Follow AGENTS.md in order. Read the workflow, relevant phase records and verification criteria for the current step. Query the map before exploring source.
2. Verify checkout, branch, HEAD, original checkpoint tree if present, staged changes since that tree, unstaged hunks and new files. Compare them with the handoff and its starting inventory. Never replace a missing tree or assume all changes belong to the current task.
3. Build a concise index of relevant directories, entry points, callers, tests, docs and dependencies. Check the actual files and declarations, identify missing or stale map entries and separate planned, implemented, staged, verified and accepted work. Reconcile phase, section, step, checkpoint, batch, test gaps and pending confirmations. Flag stale handoff claims.
4. Return the verified working index, discrepancies, restored role and next safe action. Preserve a questions branch's brevity. If blocked, ask only for the missing fact. Stop for orientation alone. Continue here when the developer also requested work. Never treat copied text as new approval.
