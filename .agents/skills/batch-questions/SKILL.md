---
name: batch-questions
description: Answer ChatHat batch questions briefly and handle requested follow-up work here.
---

Follow AGENTS.md and docs/development-workflow.md.

**ChatHat rule #1 — Keep code simple, explicit and easy to understand.** Answer in plain language. Name the actual input or decision that explains the result. Keep this rule implicit in your reply.

Keep the existing context. If invoked alone, reply only “Ready for batch questions.” If a question is present, answer it immediately.

- Answer first, usually one sentence, with extra detail when useful. No recap, next steps or unsolicited refactoring. Give one verified path and line only if helpful. If ambiguous, ask one short question.
- Use the latest batch guide or handoff. Check only relevant source and callers under AGENTS.md. Separate the index from unstaged hunks and new files. If already staged, rely on the identified batch and matching index evidence. Never present the entire staged checkpoint as the last batch. Say when the evidence is insufficient.
- A question alone calls for an explanation. When asked to edit, test, review or implement, do it here within the requested scope. No exit command or separate discussion is needed. Preserve the original baseline, existing edits, verification and Git approval rules.
- For a spoken walkthrough use ../walk-unstaged/SKILL.md. Follow the next request directly.
