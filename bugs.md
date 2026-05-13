# Bugs.md — Vquil Scraper Desktop App

**Last updated:** 2026-04-29

---

## Debug Protocol

When the user reports a bug:

1. **Read the stdout/stderr output** — it contains `print()` statements and Python tracebacks
2. **Read `D:\vquil\app.log`** — it contains structured log lines
3. **Check which code version is running** — old log entries (before `[START] Logger ready`) mean old code
4. **Add `print()` + `flush=True` + `_handler.flush()` to the suspected function**
5. **Reproduce the bug**
6. **Check stdout output first** — faster than log file
7. **Fix the bug**
8. **Document in this file with:** bug number, symptom, root cause, fix, status
9. **Keep all other code unchanged** — revert any debug changes that aren't needed after the fix

---

## BUG 1 — Save Session: cookies.keys() AttributeError

### Symptom
User clicks "Save Session" on Sessions tab. Nothing happens. No dialog. App keeps running.

### Root Cause
`AttributeError: 'list' object has no attribute 'keys'` at line 795.

User's cookies were in **Chrome DevTools format** (JSON array):
```json
[{"name": "sessionid", "value": "..."}, {"name": "csrftoken", "value": "..."}]
```

`json.loads()` returned a Python `list`, not a `dict`. Then `cookies.keys()` crashed.
The crash was inside a `log.info()` call, so it appeared as an unhandled traceback — not a caught exception.

### Fix
Handle both cookie formats:
1. Dict: `{"sessionid": "...", "csrftoken": "..."}`
2. Chrome DevTools list: `[{"name": "sessionid", "value": "..."}]`

Auto-detect and convert list → dict before storing.

### Status
**FIXED.**

### Code Changes
| Change | Line(s) | Reason |
|--------|---------|--------|
| Added cookie format detection (list vs dict) | `_save_session()` | Handle Chrome DevTools export format |
| Added STEP0-STEP8 debug prints | `_save_session()` | Pinpointed the crash |
| Added step-by-step flush at each branch | `_save_session()` | See which branch runs |

---

## BUG 2 — Save Session: 409 Conflict on upsert

### Symptom
After Bug 1 was fixed, user tries Save Session again. Gets:
```
Failed to save session:
Client error '409 Conflict' for url 'https://xdhnbivgzzjtfmidgwlt.supabase.co/rest/v1/instagram_sessions'
```

### Root Cause
The `upsert()` method sends `{"name": "...", "cookie_json": ...}` WITHOUT an `id` field.

Supabase's `merge-duplicates` upsert needs the `id` to identify which row to merge.
Without `id`, Supabase generates a new UUID and tries to INSERT — but the unique constraint on `name` rejects it → **409 Conflict**.

The session with that name already existed from a previous failed attempt.

### Fix
In `upsert()`, if no `id` is provided but `name` is:
1. First check if a row with that `name` already exists via `select_one()`
2. If yes: add the `id` to the payload, then upsert (which becomes an update)
3. If no: upsert normally (which inserts)

Also added 409 → PATCH fallback for race conditions.

### Code Change
| Change | Line(s) | Reason |
|--------|---------|--------|
| `upsert()` now checks by `name` first, adds `id` if found | `SupabaseClient.upsert()` | Fix 409 Conflict on existing sessions |
| Added 409 → PATCH fallback | `SupabaseClient.upsert()` | Handle race conditions |

### Status
**FIXED.**

---

## Debug Logs (stdout/stderr)

When running with `python -u scraper_desktop.py`, stdout captures:
- `[BUILD] Sessions tab built` — tab built OK
- `[STEP0]` through `[STEP8]` — each step of `_save_session()`
- Python tracebacks if unhandled exceptions occur
- httpx HTTP requests

**Always check stdout first** — it's faster than reading the log file.

### Reading the app.log
The log file at `D:\vquil\app.log` has structured entries:
- `[USER]` — user action (button clicks, tab switches)
- `[ACTION]` — app logic execution
- `[ERROR]` — caught errors
- `[WORKER]` — background scrape thread
- `[SCRAPE ERROR]` — scrape failed
- `[SCRAPE DONE]` — scrape completed
- `[START]` — app startup

---

## BUG 3 — Results Tab: TypeError in select() when loading comments

### Symptom
After scrape completes (77/12), switching to Results tab shows empty cards.

### Root Cause
`_load_result_comments()` called `self.db.select(..., filters=...)` but method signature is `select(..., eq=...)`.

### Fix
Changed `filters=` to `eq=` in two calls at lines 943 and 953.

### Status
**FIXED.**

---

## BUG 4 — Results Tab: empty dropdown when manually switching tabs

### Symptom
User manually switches to Results tab. Job dropdown is empty even though scrape completed.

### Root Cause
`_on_tab_changed()` only handled tab 0 (Scrape) and tab 1 (Sessions). Tab 2 (Results) had no handler to call `_load_results()`.

```python
# Missing: no elif index == 2 branch
```

### Fix
Added `elif index == 2:` branch in `_on_tab_changed()` to call `_load_results()`:
```python
elif index == 2:
    job_id = self._current_job_id if self._current_job_id else ""
    self._load_results(job_id)
```

### Status
**FIXED.**

---

## BUG 6 — Results Tab: "All" filter shows empty, "Unenriched" works

### Symptom
Comments show correctly when "Unenriched" is selected. "All" shows "No comments match this filter."

### Root Cause
Button IDs swapped in `_apply_filter`. Buttons are built as: All=1, Enriched=2, Unenriched=3. But filter logic had `btn_id==1 → Enriched` and `btn_id==2 → Unenriched`. When "All" (id=1) is selected, it runs the Enriched filter — so only enriched comments show, and since none are enriched it shows empty.

### Fix
Correct `_apply_filter` IDs:
- btn_id==2 → Enriched (was 1)
- btn_id==3 → Unenriched (was 2)

### Status
**FIXED.**

---

## BUG 5 — Results Tab: "No comments match this filter" despite 89 comments loaded

### Symptom
After scraping, clicking a job row shows correct stats (89 comments) but all 89 cards are missing. "No comments match this filter." shows instead.

### Root Cause
Two bugs combined:

**Bug 5a (FIRST):** `_load_results("")` on first tab switch: the if/else branch at line 2305-2308 called `setCurrentIndex(0)` to auto-select the first job, but never called `_load_result_comments()` for that job. Only the `else` branch called it (when a job was already selected). Result: combo shows a job but no cards are rendered.

**Bug 5b (SECOND):** Signal re-entrancy after Bug 5a fix — `_load_results` called `setCurrentIndex(0)` and `_load_result_comments` in sequence, but the combo's `currentIndexChanged` signal fired on `blockSignals(False)` causing a second call that cleared the cache.

### Debug Evidence
httpx logs confirmed comments were fetched (200 OK with 89 comments). Stats label showed correct counts. Cards never rendered.

### Fix
1. `_on_result_job_changed`: guard with `if getattr(self, "_loading_results", False): return`
2. `_load_results`: use `_loading_results` flag around combo manipulation. Fix the if/else to always call `_load_result_comments` after `setCurrentIndex(0)`:

```python
if self.results_job_combo.currentIndex() < 0 and jobs:
    self.results_job_combo.setCurrentIndex(0)
    self._load_result_comments(jobs[0]["id"])  # was missing!
elif job_id:
    self._load_result_comments(job_id)
```

### Status
**FIXED.**

---

## Known Issues (not yet fixed)

(None currently.)

---

## BUG 7 — DiscoveryEngine S1: `node_id` stale after bio loop break

### Symptom
Profile biography set correctly but external URL edge recorded on wrong node. `NameError` risk on profile node lookup.

### Root Cause
After `for nid, node in self.nodes.items(): ... break`, `node_id` held the last value from the outer BFS loop — not the matched profile node.

### Fix
Introduced `profile_nid = None`, set before `break`, used for the parent-child edge in the external URL block.

### Status
**FIXED.** `discovery_engine.py` lines 97-111.

---

## BUG 8 — S2 @handle: `child_ids.append` outside if block

### Symptom
Empty strings leaked into BFS queue when duplicate handles were encountered.

### Root Cause
`child_ids.append(handle_id)` was at the same indentation as `if handle_id and profile_nid:`, not inside it. Duplicate handles caused `_add_node` to return `""`, which was appended anyway.

### Fix
Moved `child_ids.append(handle_id)` inside the `if` block.

### Status
**FIXED.** `discovery_engine.py` lines 139-143.

---

## BUG 9 — `extract_link`: HTML regex on DOM text (zero matches always)

### Symptom
S4 structured extraction (company name, about, contact, social links) always returned empty — only "Page text" populated.

### Root Cause
`_playwright_page()` returns DOM inner text (rendered text), not HTML source. All `<meta>` and `href` regex searches returned nothing.

### Fix
Added `_playwright_page_html()` helper using `page.content()` for raw HTML regex extraction. `extract_link()` now uses HTML for meta tags + social hrefs, DOM text for contact keyword scanning.

### Status
**FIXED.** `extractor.py` lines 78-96, 146-220.

---

## BUG 10 — `_playwright_page_html`: VPN proxy not passed

### Symptom
VPN users silently got non-proxied HTML extraction for S4 links.

### Root Cause
`_playwright_page_html()` launched Chromium without `--proxy-server` even when `self.vpn` was set.

### Fix
Added VPN proxy args: `if self.vpn: browser_args.append(f"--proxy-server={self.vpn}")`.

### Status
**FIXED.** `extractor.py` line 88.

---

## BUG 11 — `EnrichWorker.run()` didn't emit `collected_text` or `li_profile_url`

### Symptom
`enrichment_jobs` always got empty `collected_text`. `quantrix_prospects` always got empty `linkedin_url`.

### Root Cause
`result_ready.emit()` omitted these two fields even though values were computed/stored inside the worker.

### Fix
Added `"collected_text": all_text` and `"li_profile_url": self.li_profile_url` to the emitted dict.

### Status
**FIXED.** `enrichment_worker.py` lines 110-128.

---

## BUG 12 — `icp_config` parameter silently ignored in `EnrichWorker`

### Symptom
`MainWindow._enrich_comment` loaded ICP from DB and passed to `EnrichWorker`, but `run()` re-loaded from DB anyway — redundant DB call, passed value discarded.

### Root Cause
`run()` called `self._load_icp_config()` instead of using `self.icp` (stored from constructor arg).

### Fix
Replaced `icp = self._load_icp_config()` with `icp = self.icp`. Removed duplicate `_load_icp_config()` from `enrichment_worker.py` — `MainWindow` owns the load; worker consumes.

### Status
**FIXED.** `enrichment_worker.py` line 64.

---

## BUG 13 — Enrich button has no hover feedback

### Symptom
User clicks Enrich and doesn't know if the app is frozen or working. No visual feedback on hover.

### Fix
Added glow effect via `enterEvent`/`leaveEvent` handlers:
- Default: `#6b21a8` purple, no border
- Hover: `#7c3aed` lighter purple, `#a78bfa` border, `box-shadow: 0 0 12px 2px rgba(139,92,246,0.6)` glow
- Added `setCursor(PointingHandCursor)` and `WA_Hover` attribute

### Status
**FIXED.** `scraper_desktop.py` lines 2638–2657.

---

## BUG 14 — Cookies `None` when enriching from Results tab

### Symptom
User enriches a comment from the Results tab. Discovery finds only the root profile node (0 children). S2/S4/S5 waterfall never fires.

### Root Cause
Cookies were looked up from `session_combo` and `monitor_session_combo` — both on the **Scrape tab**. When enriching from the Results tab, neither combo had a valid selection, so `cookies = None`. Instaloader had no session → `get_posts()` failed silently → zero children.

### Fix
Added fallback: if no combo selection, query `instagram_sessions` ordered by `created_at.desc` and use the most recent session's cookies. Also added log lines so this is visible in the output.

### Status
**FIXED.** `scraper_desktop.py` lines 2751–2774.

---

## ENRICHMENT WATERFALL DIAGNOSIS (2026-04-30)

**Symptom:** Discovery found 1 node, extracted 109 chars. No S2/S4/S5 stages fired.

**Log evidence:**
```
[DISCOVERY] Visiting instagram:profile:0 | depth=0
[DISCOVERY] Done. Total nodes: 1
[EXTRACT] instagram:profile:0 -> 109 chars
```

**Root cause chain:**
1. **Cookies `None`** (Bug 14) — instaloader had no session → `get_posts()` failed silently
2. **S1 returned 0 children** — `Profile.from_username()` succeeded (biography captured), but `get_posts()` and `get_tagged_posts()` raised exceptions caught by the try/except block
3. **BFS queue emptied** after root node → S2/S4/S5 never reached

**Secondary:** `extract_profile` for IG uses `_requests_extract` (unauthenticated) → IG blocks → near-zero chars on extraction pass. But discovery already captured 109-char bio via instaloader.

**Most likely actual cause:** Instagram session cookies are expired. `sessionid` works for basic profile metadata but fails on the GraphQL endpoints needed for post listings.

**Likelihood:**
- Expired cookies: ~65%
- Cookies `None` (Bug 14): ~20% (now fixed with fallback)
- `commenter_profile_url` empty: ~10% (ruled out — GraphQL scraper populates it)
- Instaloader anti-bot: ~5%

**Fixes applied:**
1. Hover glow on Enrich button — `scraper_desktop.py` enterEvent/leaveEvent
2. Cookies fallback to most recent session — `scraper_desktop.py`
3. User must re-export fresh cookies from Instagram (the actual fix for the 65% cause)

---

## BUG 15 — `upsert()` crashes on empty Supabase response body

### Symptom
User pastes cookies and saves. Dialog shows:
```
Failed to save session:
Expecting value: line 1 column 1 (char 0)
```

### Root Cause
Supabase returns an empty HTTP body in some upsert conditions (especially after conflict resolution with `merge-duplicates`). `resp.json()` raises `JSONDecodeError` on empty string.

The PATCH fallback branch already had the guard:
```python
return patch_resp.json() if patch_resp.text else {}
```
But the POST branch at line 129 did not.

### Fix
Apply same guard to POST branch in `upsert()` and to `insert()`:
```python
result = resp.json() if resp.text else {}
```

### Status
**FIXED.** `scraper_desktop.py` lines 105, 129.

---

## BUG C — `platform` parameter ignored in `_enrich_comment`; LI comments trigger both IG and LI discovery

### Symptom
Enriching a LinkedIn comment causes both Instagram and LinkedIn discovery to run. Instagram runs first (finds nothing) then LinkedIn runs.

### Root Cause
`_enrich_comment` unconditionally assigned `comment.get("commenter_profile_url", "")` to `ig_profile_url` via the `profile_url` variable (line 2779). For a LI comment, `commenter_profile_url` is a LinkedIn URL — so the IG node in the discovery graph received a LinkedIn URL.

Simultaneously, the LI branch correctly derived the LinkedIn URL from `commenter_username`. Result: `ig_profile_url` and `li_profile_url` were both non-empty → `DiscoveryEngine.run()` seeded both nodes → both discovery paths fired.

The `platform` parameter was stored on `EnrichWorker` but never used to gate which URL was populated.

### Fix
Replaced the single-variable derivation with explicit platform-gated assignment:
- `platform == "instagram"`: `ig_profile_url = comment.get("commenter_profile_url", "")`, `li_profile_url = ""`
- `platform == "linkedin"`: `li_profile_url = f"https://linkedin.com/in/{username}"`, `ig_profile_url = ""`
- `EnrichWorker` call updated to use new `ig_profile_url` variable

### Status
**FIXED.** `scraper_desktop.py` lines 2743-2752, 2782.

---

## BUG 16 — BFS Waterfall: POST nodes route to wrong discovery function (S2 never fires)

### Symptom
Discovery finds profile and post nodes, but post nodes have 0 children. S4 (external links) and S5 (@handles) never cascade from posts.

### Root Cause
Two compounding bugs:

**Bug 16a (primary):** In `run()`, all IG nodes without an explicit type handler fell through to `_discover_instagram()`. POST nodes have `node.platform == "instagram"` but `_discover_instagram()` is designed for profile URLs only. When passed a post URL like `https://instagram.com/p/ABC123/`, it extracts username `"p"` which is in the blocklist — returns `[]` immediately. Post nodes get visited but produce zero children.

**Bug 16b (secondary):** `_discover_instagram()` mixed node_id strings into `child_ids` alongside raw URLs. The BFS loop's `if child in self.nodes` branch matched a node_id, but `_infer_type(node_id)` had no case for node_id strings — fell through to `NodeType.PROFILE`, creating phantom PROFILE nodes for what should be TAGGED_ACCOUNT handles.

### Fix
1. Added `_post_cache: dict[str, object]` to store instaloader `Post` objects keyed by shortcode during S1 (profile discovery).
2. Moved caption extraction (links + @handles) out of `_discover_instagram` and into a new `_discover_post()` method. `_discover_instagram` now only queues post URLs and stores the `Post` object in `_post_cache`.
3. Added explicit `elif node.node_type == NodeType.POST:` routing in `run()` that calls `_discover_post()` — the S2 waterfall stage.
4. `_discover_post` reads the cached `Post` object, extracts links + @handles, calls `_add_node` for handles, and records edges correctly on the POST node.
5. Removed the spurious `child_ids.append(handle_id)` from `_discover_instagram`.

### Waterfall flow after fix
```
S1 (profile) → queues post URLs + stores Post objects in _post_cache
BFS visits POST node → _discover_post() (S2)
                     → extracts external links → LINK nodes (S4)
                     → extracts @handles → TAGGED_ACCOUNT nodes (S5)
                     → records edges on POST node
```

### Status
**FIXED.** `enrichment/discovery_engine.py` — `_post_cache` (line 51), `_discover_post()` (lines 139-168), routing in `run()` (lines 341-342), post loop in `_discover_instagram` (lines 122-131).

---

## BUG 18 — `SupabaseClient.select()` rejects `limit` kwarg

### Symptom
```
Enrich failed: SupabaseClient.select() got an unexpected keyword argument 'limit'
```

### Root Cause
There are two `SupabaseClient` classes:
- `supabase_client.py` — shared module, already had `limit`/`offset` params
- `scraper_desktop.py` lines 71-1017 — duplicate class, `select()` had no `limit`/`offset` params

Callers at `scraper_desktop.py` line 2467 called `self.db.select(..., limit=1)` but the local class rejected it.

### Fix
Added `limit: int = 0, offset: int = 0` parameters to `scraper_desktop.py`'s `select()` method. URL params appended conditionally when > 0.

### Status
**FIXED.** `scraper_desktop.py` line 90.

---

## BUG 19 — `anthropic` 0.18.0 incompatible with `httpx` 0.28.1 (`proxies` → `proxy`)

### Symptom
```
Enrich failed: Client.__init__() got an unexpected keyword argument 'proxies'
```
Enrichment pipeline reaches the LLM filter stage (after discovery + extraction complete) then crashes.

### Root Cause
`anthropic` SDK 0.18.0 passes `proxies=...` to httpx internally. httpx 0.28.1 renamed this parameter to `proxy`. Version mismatch caused TypeError when the Anthropic client initialized its HTTP transport.

### Fix
Upgraded `anthropic` from 0.18.0 to 0.97.0 (`pip install "anthropic>=0.30.0"`). Newer SDK uses httpx 0.25+ which correctly uses `proxy` param.

### Status
**FIXED.** Package upgrade — `anthropic 0.18.0` → `0.97.0`.

### Dependencies
- `anthropic>=0.30.0` now requires `httpx<1,>=0.25.0` (already satisfied: 0.28.1)

---

## BUG D — Reddit time filter: removed spinbox, restored original radio buttons

### Symptom
Time filter was fixed radio buttons: Day / Week / Month / Year / All (subreddit tab) and Hour / Day / Week / Month / Year / All (search tab).

### Fix
Replaced radio buttons with `QSpinBox` in both Reddit tabs so users could type a custom number of days.

### Status
**REVERTED** (2026-05-01). User preferred keeping the original radio button filters. Spinbox deleted, radio buttons restored.
- Subreddit tab: Day / Week / Month / Year / All (radio buttons)
- Search tab: Hour / Day / Week / Month / Year / All (radio buttons)
- `time_filter` properly passed to worker via radio button group

---

## ENHANCEMENT — Reddit time filter applies to Hot/New (not just Top)

### Before
`tf` was only set when `sort_order == "top"`; `hot()` and `new()` were called with `time_filter=None`.

### After
`tf` is always `self.time_filter` for all sort orders. PRAW's `hot()` and `new()` both accept the `time_filter` parameter.

### Files changed
| File | Line | Change |
|------|------|--------|
| `scrapers/reddit_worker.py` | 139 | `tf = self.time_filter if self.sort_order == "top" else None` → `tf = self.time_filter` |
| `scraper_desktop.py` | 2006 | `fl.addRow("Time filter:", tl)` → `QLabel` with tooltip |

### Status
**DONE** (2026-05-01).

