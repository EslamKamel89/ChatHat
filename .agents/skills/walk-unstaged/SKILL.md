---
name: walk-unstaged
description: Give a short, screen-reader-friendly walkthrough of ChatHat’s unstaged and untracked production code in execution order. Use for a requested spoken walkthrough, including during batch questions.
---

Follow AGENTS.md and docs/development-workflow.md.

**ChatHat rule #1 — Keep code simple, explicit and easy to understand.** Follow one concrete input and make the decisions and effects easy to hear. Point out hidden state only when it affects the path.

A walkthrough alone explains code without changes. Follow AGENTS.md for navigation. Handle separately requested actions here under their own verification and approval rules.

1. From the repository root list `git diff --name-status` and `git ls-files --others --exclude-standard`. Default to the latest batch. For named files or an explicit path, explain that scope even when unchanged. Prefer new production code and the tracked wiring that activates it. Skip secrets, generated output, vendor files, lockfile churn, tests, fixtures, maps and documentation. If no eligible code remains, say so in one sentence and stop.
2. Inspect `git diff -- path` against the index, read relevant new files directly and use `git show :path` for deleted code. For an unstaged walkthrough of partially staged files explain only the unstaged delta. For a batch walkthrough mention existing context only to connect calls. Do not substitute HEAD or explain older staged batches. Verify current line numbers, method names and callers against source.
3. Choose one consequential path. Start at the actual trigger, such as a FastAPI route, HTMX interaction, request, command or job. Carry one fictional input through the smallest useful sequence. Explain the decisive call or condition aloud using the real identifiers. Name the owning connection, verified actor, permission decision, transaction, return or failure and cleanup only where relevant. Explain an unfamiliar API briefly at first use. Point out a proven risk in context.
4. End with one place to pause and the value to inspect. Distinguish observed code from runtime assumptions.

Write every user-facing message in plain text only, including progress updates, longer walkthroughs and the closing debugging tip. Never use Markdown syntax, backticks, inline code, code blocks, headings, lists, tables, links, diagrams or diff dumps. A request for more detail changes only the length.

Use short, natural paragraphs with one idea per paragraph. Aim for fewer than 120 words unless the developer asks for more. Connect steps with spoken transitions. Describe what the code does in words. For example, say “If the membership check fails, the operation stops before the write.” Avoid reading operators or punctuation aloud.

Assume the developer is following along in VS Code while listening. Give the navigation cue before the explanation. Start with the repository-relative file location, verified line and method or nearby searchable identifier. For example, “Open the route module and go to the line where the handler checks membership.” Identify index-only locations explicitly.

Stay on one small block long enough to explain what comes in, what changes and what happens next. Use the names visible in the editor. Give a fresh line number when moving to another block. Avoid narrating every line or relying on phrases like “over here.”

Before following a call, name the method and the value to track. Give the destination file and line in a new paragraph. When execution returns, guide the listener back to the caller by file and line and explain how it uses the result. End at the verified line where the developer can place a breakpoint and name the value to inspect. Follow the next request directly.
