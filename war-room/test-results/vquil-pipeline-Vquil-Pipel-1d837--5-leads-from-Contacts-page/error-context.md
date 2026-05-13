# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: vquil-pipeline.spec.ts >> Vquil Pipeline E2E — Enrich, Leads, Email Composer >> 2. Enrich 5 leads from Contacts page
- Location: e2e\vquil-pipeline.spec.ts:58:7

# Error details

```
Error: No Enrich buttons found. Cannot proceed.
```

# Page snapshot

```yaml
- generic [active] [ref=e1]:
  - generic [ref=e2]:
    - complementary [ref=e3]:
      - generic [ref=e4]:
        - img [ref=e6]
        - generic [ref=e10]: WAR ROOM
      - button "Notifications" [ref=e12] [cursor=pointer]:
        - img [ref=e14]
        - generic [ref=e17]: Notifications
      - navigation [ref=e18]:
        - link "ICP Reports" [ref=e19] [cursor=pointer]:
          - /url: /icp-reports
          - img [ref=e20]
          - generic [ref=e22]: ICP Reports
        - link "ICP Config" [ref=e23] [cursor=pointer]:
          - /url: /icp-config
          - img [ref=e24]
          - generic [ref=e25]: ICP Config
        - link "Unprocessed" [ref=e26] [cursor=pointer]:
          - /url: /unprocessed
          - img [ref=e27]
          - generic [ref=e31]: Unprocessed
        - link "Rival Ops" [ref=e32] [cursor=pointer]:
          - /url: /rival-ops
          - img [ref=e33]
          - generic [ref=e35]: Rival Ops
        - link "Outbound Sequences" [ref=e36] [cursor=pointer]:
          - /url: /sequences
          - img [ref=e37]
          - generic [ref=e40]: Outbound Sequences
        - link "Campaigns" [ref=e41] [cursor=pointer]:
          - /url: /campaigns
          - img [ref=e42]
          - generic [ref=e45]: Campaigns
        - link "Task Board" [ref=e46] [cursor=pointer]:
          - /url: /tasks
          - img [ref=e47]
          - generic [ref=e50]: Task Board
        - link "Contacts" [ref=e51] [cursor=pointer]:
          - /url: /contacts
          - img [ref=e52]
          - generic [ref=e56]: Contacts
        - link "Leads" [ref=e58] [cursor=pointer]:
          - /url: /leads
          - img [ref=e59]
          - generic [ref=e63]: Leads
        - link "Scripts Library" [ref=e64] [cursor=pointer]:
          - /url: /scripts
          - img [ref=e65]
          - generic [ref=e67]: Scripts Library
        - link "Settings" [ref=e68] [cursor=pointer]:
          - /url: /settings
          - img [ref=e69]
          - generic [ref=e72]: Settings
      - button [ref=e73] [cursor=pointer]:
        - img [ref=e74]
      - button "New Deal" [ref=e77] [cursor=pointer]:
        - img [ref=e78]
        - text: New Deal
    - main [ref=e80]:
      - generic [ref=e81]:
        - generic [ref=e82]:
          - generic [ref=e83]:
            - heading "Contacts" [level=1] [ref=e84]
            - paragraph [ref=e85]:
              - text: 0 contacts
              - generic [ref=e86]:
                - generic [ref=e87]: 0 pending
                - generic [ref=e88]: 0 passed
                - generic [ref=e89]: 0 rejected
          - generic [ref=e90]:
            - button "Refresh" [ref=e91] [cursor=pointer]:
              - img [ref=e92]
            - generic [ref=e97]:
              - img [ref=e98]
              - textbox "Search contacts..." [ref=e101]
        - paragraph [ref=e103]: Enrich contacts to fill missing data, then run ICP Check to move them to the Pipeline. Only run ICP Check when you have enough confident data (industry + country + seniority).
        - paragraph [ref=e105]: Failed to fetch
        - table [ref=e108]:
          - rowgroup [ref=e109]:
            - row "Contact Company Industry Country Seniority Size Web LinkedIn Instagram Twitter Email Actions" [ref=e110]:
              - columnheader [ref=e111]:
                - button [ref=e112] [cursor=pointer]:
                  - img [ref=e113]
              - columnheader "Contact" [ref=e115]
              - columnheader "Company" [ref=e116]
              - columnheader "Industry" [ref=e117]
              - columnheader "Country" [ref=e118]
              - columnheader "Seniority" [ref=e119]
              - columnheader "Size" [ref=e120]
              - columnheader "Web" [ref=e121]
              - columnheader "LinkedIn" [ref=e122]
              - columnheader "Instagram" [ref=e123]
              - columnheader "Twitter" [ref=e124]
              - columnheader "Email" [ref=e125]
              - columnheader "Actions" [ref=e126]
          - rowgroup [ref=e127]:
            - row "No contacts yet — scrape competitor profiles to add them here" [ref=e128]:
              - cell "No contacts yet — scrape competitor profiles to add them here" [ref=e129]
        - generic [ref=e130]: Showing 0 of 0 contacts
  - alert [ref=e131]
```

# Test source

```ts
  1   | import { test, expect, Page } from '@playwright/test';
  2   | 
  3   | const PASSWORD = 'mishra01';
  4   | const BASE_URL = 'http://localhost:3000';
  5   | 
  6   | /**
  7   |  * Login helper — sets the auth cookie directly to avoid form timing issues
  8   |  * when running in parallel with other workers.
  9   |  */
  10  | async function login(page: Page) {
  11  |   await page.goto(`${BASE_URL}/login`, { waitUntil: 'domcontentloaded' });
  12  |   // Set auth cookie directly (same mechanism as the login form)
  13  |   await page.context().addCookies([{
  14  |     name: 'war_room_auth',
  15  |     value: 'authenticated',
  16  |     domain: 'localhost',
  17  |     path: '/',
  18  |     httpOnly: false,
  19  |     sameSite: 'Strict',
  20  |   }]);
  21  |   // Also set via cookie store as document.cookie (for SameSite=Strict)
  22  |   await page.evaluate(() => {
  23  |     document.cookie = `war_room_auth=authenticated; path=/; max-age=${60 * 60 * 24 * 30}; SameSite=Strict`;
  24  |   });
  25  | }
  26  | 
  27  | test.describe('Vquil Pipeline E2E — Enrich, Leads, Email Composer', () => {
  28  | 
  29  |   test.beforeEach(async ({ page }) => {
  30  |     page.on('console', msg => {
  31  |       if (msg.type() === 'error') {
  32  |         console.error(`[CONSOLE ERROR] ${msg.text()}`);
  33  |       }
  34  |     });
  35  |     // Always start logged in
  36  |     await login(page);
  37  |   });
  38  | 
  39  |   // ── Step 1: Contacts page loads ──────────────────────────────────────────────
  40  |   test('1. Contacts page loads with data', async ({ page }) => {
  41  |     await page.goto(`${BASE_URL}/contacts`, { waitUntil: 'domcontentloaded' });
  42  |     await page.waitForLoadState('networkidle');
  43  | 
  44  |     // Wait for table to fully load (not just skeleton rows)
  45  |     await page.waitForSelector('table tbody tr', { timeout: 15000 });
  46  |     await page.waitForTimeout(2000);
  47  | 
  48  |     const rows = await page.locator('table tbody tr').count();
  49  |     console.log(`[1] Contacts page loaded — ${rows} rows visible`);
  50  |     expect(rows).toBeGreaterThan(0);
  51  | 
  52  |     const h1 = await page.locator('h1').textContent();
  53  |     console.log(`[1] Page title: "${h1}"`);
  54  |     expect(h1).toContain('Contacts');
  55  |   });
  56  | 
  57  |   // ── Step 2: Enrich 5 leads ──────────────────────────────────────────────────
  58  |   test('2. Enrich 5 leads from Contacts page', async ({ page }) => {
  59  |     await page.goto(`${BASE_URL}/contacts`, { waitUntil: 'domcontentloaded' });
  60  |     await page.waitForLoadState('networkidle');
  61  |     await page.waitForSelector('table tbody tr', { timeout: 15000 });
  62  |     await page.waitForTimeout(2000);
  63  | 
  64  |     const totalRows = await page.locator('table tbody tr').count();
  65  |     console.log(`[2] Total contact rows: ${totalRows}`);
  66  | 
  67  |     if (totalRows === 0) {
  68  |       throw new Error('No contacts found on the Contacts page. Cannot proceed with enrichment.');
  69  |     }
  70  | 
  71  |     const enrichButtons = page.locator('button:has-text("Enrich")');
  72  |     const enrichCount = await enrichButtons.count();
  73  |     console.log(`[2] Found ${enrichCount} Enrich buttons`);
  74  | 
  75  |     if (enrichCount === 0) {
> 76  |       throw new Error('No Enrich buttons found. Cannot proceed.');
      |             ^ Error: No Enrich buttons found. Cannot proceed.
  77  |     }
  78  | 
  79  |     const leadsToEnrich = Math.min(5, enrichCount);
  80  |     const enrichedResults: Array<{
  81  |       index: number;
  82  |       name: string;
  83  |       email: string;
  84  |       industry: string;
  85  |       country: string;
  86  |       seniority: string;
  87  |     }> = [];
  88  | 
  89  |     for (let i = 0; i < leadsToEnrich; i++) {
  90  |       // Re-locate fresh to avoid stale references
  91  |       const enrichBtn = page.locator('button:has-text("Enrich")').nth(i);
  92  | 
  93  |       // Capture row data before clicking
  94  |       const rowLocator = enrichBtn.locator('xpath=ancestor::tr');
  95  |       const rowCells = rowLocator.locator('td');
  96  | 
  97  |       const nameText = await rowCells.nth(1).textContent().catch(() => 'Unknown');
  98  |       const emailText = await rowCells.nth(11).textContent().catch(() => 'N/A');
  99  |       const industryText = await rowCells.nth(3).textContent().catch(() => 'N/A');
  100 |       const countryText = await rowCells.nth(4).textContent().catch(() => 'N/A');
  101 |       const seniorityText = await rowCells.nth(5).textContent().catch(() => 'N/A');
  102 | 
  103 |       console.log(`[2] Enriching ${i + 1}/${leadsToEnrich}: "${nameText?.trim()}"`);
  104 | 
  105 |       // Click enrich
  106 |       await enrichBtn.click();
  107 |       await page.waitForTimeout(800);
  108 | 
  109 |       // Wait for the API call to complete — look for the toast to appear
  110 |       // (the button will re-enable and show "Enrich" again)
  111 |       try {
  112 |         await page.waitForFunction(
  113 |           (idx: number) => {
  114 |             const btns = Array.from(document.querySelectorAll('button')) as HTMLButtonElement[];
  115 |             const match = btns.find(b => b.textContent?.trim() === 'Enrich' && !b.disabled);
  116 |             return match !== undefined;
  117 |           },
  118 |           i,
  119 |           { timeout: 30000 }
  120 |         );
  121 |       } catch {
  122 |         console.warn(`[2] Enrich ${i + 1} timed out waiting for completion — continuing`);
  123 |       }
  124 | 
  125 |       // Check for toast notification
  126 |       const toastEl = page.locator('[class*="fixed bottom"]');
  127 |       const toastText = await toastEl.textContent().catch(() => '');
  128 |       if (toastText) {
  129 |         console.log(`[2] Toast: "${toastText.trim()}"`);
  130 |       }
  131 | 
  132 |       await page.waitForTimeout(500);
  133 | 
  134 |       enrichedResults.push({
  135 |         index: i + 1,
  136 |         name: nameText?.trim() || 'Unknown',
  137 |         email: emailText?.trim() || 'N/A',
  138 |         industry: industryText?.trim() || 'N/A',
  139 |         country: countryText?.trim() || 'N/A',
  140 |         seniority: seniorityText?.trim() || 'N/A',
  141 |       });
  142 |     }
  143 | 
  144 |     console.log(`[2] === Enrichment Summary ===`);
  145 |     for (const r of enrichedResults) {
  146 |       console.log(`  ${r.index}. ${r.name} | email: ${r.email} | industry: ${r.industry} | country: ${r.country} | seniority: ${r.seniority}`);
  147 |     }
  148 |     console.log(`[2] Successfully initiated enrichment for ${enrichedResults.length} leads`);
  149 |   });
  150 | 
  151 |   // ── Step 3: Leads page verification ────────────────────────────────────────
  152 |   test('3. Navigate to Leads page and verify', async ({ page }) => {
  153 |     await page.goto(`${BASE_URL}/leads`, { waitUntil: 'domcontentloaded' });
  154 |     await page.waitForLoadState('networkidle');
  155 |     await page.waitForSelector('table', { timeout: 15000 });
  156 |     await page.waitForTimeout(2000);
  157 | 
  158 |     const h1 = await page.locator('h1').textContent();
  159 |     console.log(`[3] Leads page h1: "${h1}"`);
  160 |     expect(h1).toContain('Leads');
  161 | 
  162 |     const subtitle = await page.locator('.page-subtitle').textContent().catch(() => 'N/A');
  163 |     console.log(`[3] Subtitle: "${subtitle}"`);
  164 | 
  165 |     const tableVisible = await page.locator('table').isVisible();
  166 |     expect(tableVisible).toBe(true);
  167 | 
  168 |     const leadRows = await page.locator('table tbody tr').count();
  169 |     console.log(`[3] Lead rows visible: ${leadRows}`);
  170 |     console.log(`[3] Note: Enriched leads appear here only if they passed the ICP filter.`);
  171 |   });
  172 | 
  173 |   // ── Step 4: Email composer open and close ──────────────────────────────────
  174 |   test('4. Open Email composer and close it', async ({ page }) => {
  175 |     await page.goto(`${BASE_URL}/leads`, { waitUntil: 'domcontentloaded' });
  176 |     await page.waitForLoadState('networkidle');
```