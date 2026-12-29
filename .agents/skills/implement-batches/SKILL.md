---
name: implement-batches
description: Set this ChatHat conversation branch as the implementation discussion for one assigned checkpoint. Use to implement, continue or correct one batch at a time with automatic simplification and a pause for review.
---

Follow AGENTS.md and docs/development-workflow.md.

**ChatHat rule #1 — Keep code simple, explicit and easy to understand.** Choose the clearest direct path before coding. Before presenting each batch, trace one input through the actual calls and simplify any unnecessary indirection. Keep state and dependencies explicit.

Follow the current task in any conversation. Group related work into a single reviewable batch when requested. Never create a Git branch. If only setting the role, acknowledge it and wait for the assignment. Use an inherited assignment when present. Never infer implementation permission from a plan or a question.

1. Follow AGENTS.md, the map, decisions and active plan. Verify the prepared checkout, assigned step, checkpoint, HEAD, original tree ID and preceding edits against the assignment. On first entry compare the index to that tree. On continuation account for earlier staged batches and manual edits. For a new checkpoint requested here, prepare its assignment and baseline first. Pause affected work on unexplained mismatches or missing original evidence. Never take a replacement baseline.
2. Verify the assignment against the step requirements, verification criteria and relevant API contracts. Break down this checkpoint only. Explain one small objective before editing.
3. Implement one batch directly, starting at its real entry point. Pass verified scope, actor and storage explicitly. Keep authorization, writes, failure paths and cleanup visible. Re-read current files before every increment. Preserve unrelated edits and all staged work.
4. After every batch, including corrections, read and apply `../simplify-batch/SKILL.md` automatically. Then run the preparation portion of `../finish-batch/SKILL.md` through verification only. Reuse completed checks for unchanged content. Own all test design, execution and review yourself. For the last batch, include checkpoint checks and, if it closes the step, the full coverage audit. Do not stage.
5. Present one combined result. Show the exact safe non-test diff and new files for this batch, excluding unrelated work and secrets. Summarize tests by outcome and gaps without asking for test review. Use the workflow’s reading guide with verified paths and lines in execution order, a fictional example, decisions, actual check results, gaps and the next objective. Retain the reviewed paths and hunks for comparison. Stop for confirmation, even on the last batch.

Explanations alone do not authorize edits. A correction invalidates the earlier review of those changes. When the developer approves the reviewed batch or explicitly invokes `$finish-batch`, use its finalization procedure. Wait for a request to begin the next batch unless already requested. After the last approved batch, verify the checkpoint and return the handoff to the main discussion. Never accept the checkpoint, commit, tag, stash, restore, reset or discard edits.
