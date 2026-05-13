# Vquil | lang:en

<instructions>
Follow D:/vquil/workflow.md for session management.
Check D:/vquil/rules.md for relevant rules before every task.
If no rule is relevant for the task — proceed without rules.
Before any file operation: cite line numbers from CODE_MAP.md (e.g. "lines 2351-2360 from CODE_MAP.md").
When any skill requires file operations: use CODE_MAP.md for navigation, not raw file reading.
</instructions>

<gates>
GATE-0: end of every exchange → append to block after current RAWSES marker
GATE-1: invoke @systematic-debugging before fixing any bug
GATE-2: grep CODE_MAP.md before reading any file for navigation
GATE-3: update CODE_MAP.md after every code change
GATE-4: verify with python -m py_compile before declaring done
</gates>

<refs>
CODE_MAP.md → line numbers for all code
bugs.md → bug tracker
protocol.md → development workflow
rules.md → navigation + skills + code rules + session keywords
enrichment_plan.md → enrichment waterfall design
skills.md → all 1,349 skills
workflow.md → session management mechanism
</refs>

<!-- SESSION-COUNTER: 5 -->

<!-- RAWSES-1 -->

## 2026-04-30 — Session 1

<!-- What: Fixed filter buttons -->
<!-- BUG 6: All filter showed empty. Root cause: btn_id swapped. Fixed. -->

<!-- What: Split enrichment vs filtering clearly -->
<!-- Enrichment = discovery + extraction (no LLM). Filtering = LLM holistic reasoning. Pipeline order established. -->

<!-- What: Trimmed global CLAUDE.md to 1KB -->
<!-- All skill routing now in D:/vquil/skills.md (1,349 skills). -->

<!-- What: Built skills.md in Vquil folder -->
<!-- 1,349 skills with 2-line descriptions. Loaded once, cached forever. -->

<!-- What: Added rules.md -->
<!-- Navigation rules, skills discovery, code changes, bug fixing, skill conflicts. -->

<!-- What: Updated enrichment_plan.md -->
<!-- Waterfall discovery: S1 Profile → S2 Posts → S3 Comments → S4 Links → S5 Tagged Accounts. BFS loop until max depth. -->

<!-- What: App launches and works -->
<!-- BUG 5: _load_results missing _load_result_comments call after auto-select. Fixed with _loading_results flag. -->
<!-- BUG 6: Button IDs swapped. Fixed. -->

<!-- What: Session management system built -->
<!-- JARVIZE = new session. NIGHTHAWKCOLLAPSE = move prev session to sessions/SESSION-N.md. RAWSES-N delimiters. -->
<!-- workflow.md created. rules.md updated with keywords. -->

<!-- SESSION-2 SUMMARY: Fixed Bug 18 (SupabaseClient.select limit kwarg), added rules.md with safe phrase DNORULES, Skills section (skills.md navigation), session keywords, context access rules. Deleted workflow.md. -->

<!-- RAWSES-3 -->

<!-- SESSION-4: archived to sessions/SESSION-4.md (empty — no exchanges) -->

<!-- SESSION-5: archived to sessions/SESSION-5.md -->
<!-- RAWSES-6 -->

<!-- Current session: Session 6. Active below this marker. -->
