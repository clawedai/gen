# Protocol — Read Before Every Action

**IMPORTANT: This file must be read before taking ANY action.**

---

## Pre-Flight: Read These First

Before EVERY task, read these files in order:
1. `bugs.md` — known bugs and pending issues. Never introduce a documented bug.
2. `CODE_MAP.md` — line numbers for every class, method, DB operation. Use it to navigate without re-reading.
3. `CLAUDE.md` — project session notes: stack, conventions, pending work, DB schema.
4. `protocol.md` — this file.

---

## Golden Rules

### Rule 0: Opus = Reasoning. Sonnet = Execution.
- **Opus (this session):** Only reason, plan, and dispatch based on what Sonnet reads or writes.
- **Sonnet (general-purpose subagent):** All file reads, writes, edits, Bash commands, tool execution.
- When a task requires reading or writing code, dispatch a Sonnet subagent.
- **Never skip the dispatch** — do not execute code directly in Opus unless it is a single Bash command or file read.

### Rule 1: Skills — Pull Before Every Action.
Before reading any file, fixing any bug, or writing any code:
1. Identify the domain (debugging, scraping, UI, DB, LLM, etc.)
2. Grep the skills folder: `grep -r "keyword" C:/Users/HP/.claude/skills/`
3. Invoke the relevant skill with the Skill tool.
4. Follow the skill's workflow.

Relevant skill keywords:
- `systematic-debugging` → any bug, error, crash
- `subagent-driven-development` → plan with multiple parallel steps
- `supabase-automation` → DB operations, DDL, migrations
- `linkedin-automation` → LI scraping, cookie handling
- `browser-automation` → Playwright, scraping
- `python-pro` → Python patterns, async
- `code-reviewer` → after any implementation step

### Rule 2: Read Once. Use CODE_MAP.
- Read each file ONCE per task. Capture line numbers.
- Navigate via CODE_MAP.md or Grep — never re-read the same file.
- If a file must be re-read, update the relevant section in CODE_MAP.md first.

### Rule 3: Touch Only the Target Code.
- Task on line 100 = only touch line 100.
- Do not modify lines 99 or 101 unless directly part of the task.
- If unrelated code must be touched to reach target: restore it after, verify restoration.

### Rule 4: Token Conservation.
- Use CODE_MAP.md for navigation — never re-read full files.
- Dispatch Sonnet subagents for all execution — not Opus directly.
- Keep responses under 25 words between tool calls.
- Kill the session at ~25 tool calls and start fresh.

---

## Bug Fixing Protocol

### Step 0 — Map All Causes (Do This First)
1. Read `bugs.md` — is this a known bug?
2. Read `CODE_MAP.md` — find the relevant file and method.
3. List every possible cause. Label each: **Likely / Possible / Ruled Out**.
4. Pull `systematic-debugging` skill if applicable.
5. Check evidence: stdout output, `D:\vquil\app.log`, httpx request logs.
6. Identify the **Most Likely** cause.

### Step 1 — Fix Only the Most Likely Cause
- Grep for relevant skill.
- Read only the relevant section using line numbers from CODE_MAP.
- Fix only those lines.

### Step 2 — Document
- Update `bugs.md`: bug number, symptom, root cause, fix, status.

### Step 3 — Verify
- `python -m py_compile D:/vquil/scraper_desktop.py`
- Confirm no errors, report line count.
- If errors: fix before declaring done.

---

## Feature Addition Protocol

1. Read `CODE_MAP.md` and `CLAUDE.md` — understand current state.
2. Read `enrichment_plan.md` if the feature involves enrichment.
3. Grep for relevant skills (e.g. `linkedin-automation`, `browser-automation`).
4. Identify files/methods via CODE_MAP.md.
5. Make only the required changes.
6. Update `CODE_MAP.md` with new line numbers.
7. Verify: `python -m py_compile D:/vquil/scraper_desktop.py`

---

## Before Declaring Task Complete

1. `python -m py_compile D:/vquil/scraper_desktop.py` — must pass.
2. Updated `CODE_MAP.md` if any line numbers changed.
3. Updated `bugs.md` if a bug was fixed or introduced.
4. No debug prints left in code (unless documenting a new bug).
5. Concise report: what changed, what's next, line count.
