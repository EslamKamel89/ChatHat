---
name: handoff-discussion
description: Compress a long ChatHat discussion into a concise paste-ready handoff for a fresh conversation continuing the same role, scope, Git baseline and progress.
---

Follow AGENTS.md and docs/development-workflow.md.

**ChatHat rule #1 — Keep code simple, explicit and easy to understand.** Carry this rule into the handoff. Keep the entry point, important decisions and any unresolved complexity clear for the next discussion.

Carry forward actual developer constraints and drop obsolete conversation roles. Follow the project navigation order, compare the latest conversation decisions with the current checkout and note discrepancies. Never summarize a plan as implemented or a test command as passed without evidence.

Return one self-contained Markdown block beginning with `$resume-discussion` for the developer to paste. Aim for under 350 words. Keep exact identifiers, safety boundaries and unresolved issues even if that requires more. Include only applicable items.

- Role, current request, scope, exclusions, developer preferences and phase, section, step, checkpoint and batch.
- Checkout, branch, HEAD and the original checkpoint tree ID if assigned. Separate the starting inventory, confirmed staged batches, current unstaged hunks, new files and unrelated work. Identify missing or uncertain evidence explicitly.
- What actually changed, where to read it, key decisions, reference links or research gaps and progress records. Prefer paths and symbols over copied diffs.
- Actual verification commands, outcomes, counts, skips, isolation and cleanup, remaining coverage and blockers. Distinguish reported from observed results.
- Last review and approval state, pending developer decisions and the single next action. Require a fresh project and progress index before resuming. Carry no implied approval for new edits, staging or commits.

Exclude credentials, personal data and raw logs. A handoff alone ends with the summary. Handle other explicitly requested work here.
