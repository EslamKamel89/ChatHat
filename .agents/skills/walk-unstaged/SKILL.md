---
name: walk-unstaged
description: Give a detailed spoken walkthrough of ChatHat’s unstaged and untracked production code, following calls and returns from the entry point while the developer reads along in VS Code. Use for a requested spoken walkthrough, including during batch questions.
---

Follow AGENTS.md and docs/development-workflow.md.

**ChatHat rule #1 — Keep code simple, explicit and easy to understand.** Follow one concrete input and make the decisions and effects easy to hear. Point out hidden state only when it affects the path.

A walkthrough alone explains code without changes. Follow AGENTS.md for navigation. Handle separately requested actions here under their own verification and approval rules.

1. From the repository root list `git diff --name-status` and `git ls-files --others --exclude-standard`. Default to the latest batch. For named files or an explicit path, explain that scope even when unchanged. Prefer new production code and the tracked wiring that activates it. Skip secrets, generated output, vendor files, lockfile churn, tests, fixtures, maps and documentation. If no eligible code remains, say so in one sentence and stop.
2. Inspect `git diff -- path` against the index, read relevant new files directly and use `git show :path` for deleted code. For an unstaged walkthrough of partially staged files explain only the unstaged delta. For a batch walkthrough mention existing context only to connect calls. Do not substitute HEAD or explain older staged batches. Verify current line numbers, method names and callers against source.
3. Start the walkthrough at the actual entry point. For a browser action, begin with the control that sends the request. For a direct request, begin at the matching route. For a command or job, begin at its handler. Give the file, verified line and searchable identifier before describing the trigger. Skip the opening summary and file inventory.
4. Follow one realistic input through the call stack in execution order. Trace each application call that determines the result, including nested calls. Before entering a method, name it and identify the arguments or state to follow. In a new paragraph, give the destination file and line. Explain what the method receives, which branch runs for this example, why it matters and what the method returns or changes.
5. When a method returns, take the listener back to the caller’s file and line. Name the returned value and show exactly how the caller uses it. Repeat this for each return until the original request, command or job finishes. For framework-managed calls, explain who invokes them and when. For example, trace a FastAPI dependency before the handler body and show which parameter receives its result. Distinguish a redirect or a queued job from a direct function call.
6. Spend time on the decisions that affect behavior. Where relevant, follow the verified actor, permission, query predicates, result shape, transaction owner, commit or rollback and cleanup. Explain unfamiliar APIs briefly where they affect the outcome. At a consequential branch, explain what would happen if the check failed, where the failure is handled and which later work would be skipped. Then resume the main example. Distinguish illustrative values from observed runtime facts.
7. Follow the result through rendering or the final observable effect. For a page, connect the handler’s returned data to the template or client code that displays it. If the batch has independent production entry points, cover each relevant path separately with its own trigger. Avoid repeating shared calls already explained.
8. End at one verified breakpoint. Give the file, line and exact value to inspect, the expected value for the example and what a different value would explain.

Write every user-facing message in plain text only, including progress updates, longer walkthroughs and the closing debugging tip. Never use Markdown syntax, backticks, inline code, code blocks, headings, lists, tables, links, diagrams or diff dumps. Keep this style at every level of detail.

Use short, natural paragraphs with one idea per paragraph. Give a detailed walkthrough by default, with no fixed word limit. Allow time to locate each block and understand it before moving on. Shorten the explanation when the developer asks for a summary. Connect steps with spoken transitions. Describe what the code does in words. For example, say “If the membership check fails, the operation stops before the write.” Avoid reading operators or punctuation aloud.

Assume the developer is following along in VS Code while listening. Give the navigation cue before the explanation. Start with the repository-relative file location, verified line and method or nearby searchable identifier. For example, “Open the route module and go to the line where the handler checks membership.” Identify index-only locations explicitly.

Stay on one small block at a time. Use the names visible in the editor. Give a fresh line number when moving to another block. Skip imports, routine declarations, boilerplate, obvious assignments, styling and line-by-line syntax commentary. Explain a detail only when it helps the listener understand the behavior. Leave tests, fixtures, documentation, index maintenance and verification reports out of the spoken walkthrough. Follow the next request directly.
