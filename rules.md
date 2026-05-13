# Rules — Vquil Navigation & Workflow

**THE RULES BELOW ARE MEANT TO BE FOLLOWED ALWAYS STRICTLY WITH NO EXCEPTION UNLESS EXPLICITLY DIRECTED USING THE SAFE PHRASE: `DNORULES`. IF THIS WORD IS NOT MENTIONED, YOU WILL FOLLOW THESE RULES.**

---

## MD Files — Loaded Once, Cached Forever

All MD files (CLAUDE.md, CODE_MAP.md, bugs.md, rules.md, skills.md, enrichment_plan.md) are loaded once per project into Claude Code context. After that they are **cached** — no reload needed across new chats or compaction.

**Never re-read MD files to refresh context.** If context is lost or stale, do not re-read the file — just ask the user or work from what is already loaded.

---

## Skills — Discovery

- Before every action (planning OR execution): invoke the relevant skill first
- Search for relevant skills via `skills.md` only — never go directly to the skills folder
- skills.md is the single source of truth for skill discovery

---

## Navigation Rule (Non-Negotiable)

**NEVER read the raw codebase top-to-bottom for navigation.**

When fixing an issue at a segment:
1. Go UP to CODE_MAP.md
2. Navigate to the needed segment from CODE_MAP.md
3. Read only that segment
4. **Cite the line number** from CODE_MAP.md in the operation

---

## Code Changes

- After EVERY alteration, addition, or deletion of code: update CODE_MAP.md immediately
- CODE_MAP.md is the single source of truth for line numbers and file locations

---

## Bug Fixing

- Always use `@bug-hunter` skill first — never guess root cause
- Never read raw codebase for navigation — use CODE_MAP.md
- Write plain English bug descriptions (not code lines)
- Fix root cause, not symptoms
- Update bugs.md after fixing each bug

---

## Session Keywords (workflow.md)
- `JARVIZE` → start new session in CLAUDE.md (add RAWSES-N delimiters)
- `NIGHTHAWKCOLLAPSE` → collapse previous session to sessions/SESSION-N.md + 3-5 line summary
- See `D:/vquil/workflow.md` for full mechanism

## Context Access — Strict

**ONLY access these files for context:**
- CLAUDE.md
- sessions/SESSION-N.md (only if user asks about that session)

**NEVER access:**
- Chat history files
- Conversation transcripts
- CLI session logs
- Any other history source

User must explicitly allow access to any other context source. Without explicit permission — I work from MD files only.

## Remembered Context — Same Workflow

If I "remember" something from chat history or any other source:
1. I must still follow the same workflow: CLAUDE.md → sessions/SESSION-N.md
2. I cannot pull remembered context directly — it must be traced through the MD files
3. If the context doesn't exist in MD files, I say "I don't have that in context" rather than recall it

## Session Log Management
- At end of every session: collapse previous day's session into one-liner in CLAUDE.md session log
- Current day's section stays intact
- One-liner format: `<!-- YYYY-MM-DD: [what was done in 5 words] -->`

## Skill File Operations

When any skill requires file operations: always use CODE_MAP.md for navigation. Skills may override process, but not the navigation method.
