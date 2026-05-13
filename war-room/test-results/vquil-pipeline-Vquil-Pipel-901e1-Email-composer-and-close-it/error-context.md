# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: vquil-pipeline.spec.ts >> Vquil Pipeline E2E — Enrich, Leads, Email Composer >> 4. Open Email composer and close it
- Location: e2e\vquil-pipeline.spec.ts:174:7

# Error details

```
Error: No Email buttons found on Leads page. This means no leads have email addresses (expected if no prospects passed the ICP filter). Leads page status: "Loading..."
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
        - link "Leads" [ref=e57] [cursor=pointer]:
          - /url: /leads
          - img [ref=e58]
          - generic [ref=e62]: Leads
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
            - heading "Leads" [level=1] [ref=e84]
            - paragraph [ref=e85]: Loading...
          - generic [ref=e86]:
            - button "Refresh" [ref=e87] [cursor=pointer]:
              - img [ref=e88]
            - generic [ref=e93]:
              - img [ref=e94]
              - textbox "Search leads..." [ref=e97]
        - table [ref=e99]:
          - rowgroup [ref=e100]:
            - row "Contact Company Position Industry Website LinkedIn Instagram Twitter Phone Email Email" [ref=e101]:
              - columnheader "Contact" [ref=e102]
              - columnheader "Company" [ref=e103]
              - columnheader "Position" [ref=e104]
              - columnheader "Industry" [ref=e105]
              - columnheader "Website" [ref=e106]
              - columnheader "LinkedIn" [ref=e107]
              - columnheader "Instagram" [ref=e108]
              - columnheader "Twitter" [ref=e109]
              - columnheader "Phone" [ref=e110]
              - columnheader "Email" [ref=e111]
              - columnheader "Email" [ref=e112]
          - rowgroup [ref=e113]:
            - row [ref=e114]:
              - cell [ref=e115]
              - cell [ref=e119]
              - cell [ref=e121]
              - cell [ref=e123]
              - cell [ref=e125]
              - cell [ref=e127]
              - cell [ref=e129]
              - cell [ref=e131]
              - cell [ref=e133]
            - row [ref=e135]:
              - cell [ref=e136]
              - cell [ref=e140]
              - cell [ref=e142]
              - cell [ref=e144]
              - cell [ref=e146]
              - cell [ref=e148]
              - cell [ref=e150]
              - cell [ref=e152]
              - cell [ref=e154]
            - row [ref=e156]:
              - cell [ref=e157]
              - cell [ref=e161]
              - cell [ref=e163]
              - cell [ref=e165]
              - cell [ref=e167]
              - cell [ref=e169]
              - cell [ref=e171]
              - cell [ref=e173]
              - cell [ref=e175]
            - row [ref=e177]:
              - cell [ref=e178]
              - cell [ref=e182]
              - cell [ref=e184]
              - cell [ref=e186]
              - cell [ref=e188]
              - cell [ref=e190]
              - cell [ref=e192]
              - cell [ref=e194]
              - cell [ref=e196]
            - row [ref=e198]:
              - cell [ref=e199]
              - cell [ref=e203]
              - cell [ref=e205]
              - cell [ref=e207]
              - cell [ref=e209]
              - cell [ref=e211]
              - cell [ref=e213]
              - cell [ref=e215]
              - cell [ref=e217]
        - generic [ref=e219]: Showing 0 of 0 ICP-passed leads
  - alert [ref=e220]
```

# Test source

```ts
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
  177 |     await page.waitForSelector('table', { timeout: 15000 });
  178 |     await page.waitForTimeout(2000);
  179 | 
  180 |     const emailBtns = page.locator('button:has-text("Email")');
  181 |     const emailBtnCount = await emailBtns.count();
  182 |     console.log(`[4] Email buttons on Leads page: ${emailBtnCount}`);
  183 | 
  184 |     if (emailBtnCount === 0) {
  185 |       // Check the contacts page for leads that might have email
  186 |       await page.goto(`${BASE_URL}/contacts`, { waitUntil: 'domcontentloaded' });
  187 |       await page.waitForLoadState('networkidle');
  188 |       await page.waitForTimeout(2000);
  189 | 
  190 |       const contactsEmailCol = await page.locator('table tbody tr td:nth-child(12)').allTextContents();
  191 |       const contactsWithEmail = contactsEmailCol.filter(t => t && t.trim() !== '—');
  192 |       console.log(`[4] Contacts with email: ${contactsWithEmail.length}`);
  193 | 
  194 |       const subtitle = await page.goto(`${BASE_URL}/leads`).then(() =>
  195 |         page.locator('.page-subtitle').textContent().catch(() => 'N/A')
  196 |       ).catch(() => 'N/A');
  197 | 
> 198 |       throw new Error(
      |             ^ Error: No Email buttons found on Leads page. This means no leads have email addresses (expected if no prospects passed the ICP filter). Leads page status: "Loading..."
  199 |         `No Email buttons found on Leads page. ` +
  200 |         `This means no leads have email addresses (expected if no prospects passed the ICP filter). ` +
  201 |         `Leads page status: "${subtitle}"`
  202 |       );
  203 |     }
  204 | 
  205 |     // Click Email button
  206 |     await emailBtns.first().click();
  207 |     await page.waitForTimeout(1000);
  208 | 
  209 |     // Look for the composer modal — it uses ComposerModal which renders a fixed overlay
  210 |     const composerModal = page.locator('[class*="fixed"], [class*="modal"], [role="dialog"]').filter({ hasText: /to:|subject|body|compose/i });
  211 |     const modalVisible = await composerModal.isVisible().catch(() => false);
  212 |     console.log(`[4] Composer modal visible: ${modalVisible}`);
  213 | 
  214 |     if (!modalVisible) {
  215 |       // Check if any dialog appeared
  216 |       const dialogs = await page.locator('[role="dialog"]').count();
  217 |       const fixedElements = await page.locator('[class*="fixed inset-0"]').count();
  218 |       console.log(`[4] Dialog elements: ${dialogs}, Fixed overlay elements: ${fixedElements}`);
  219 | 
  220 |       // Take screenshot to see what appeared
  221 |       await page.screenshot({ path: 'D:/PEAK/war-room/test-screenshots/vquil-composer-attempt.png' });
  222 |       console.log(`[4] Screenshot saved to test-screenshots/vquil-composer-attempt.png`);
  223 |     }
  224 | 
  225 |     // Close the modal — try multiple strategies
  226 |     let closed = false;
  227 | 
  228 |     // Strategy 1: Click Cancel or Close button
  229 |     const closeBtn = page.locator('button:has-text("Cancel"), button:has-text("Close"), button[aria-label="Close"]').first();
  230 |     if (await closeBtn.isVisible().catch(() => false)) {
  231 |       await closeBtn.click();
  232 |       closed = true;
  233 |       console.log('[4] Closed via Cancel/Close button');
  234 |     }
  235 | 
  236 |     // Strategy 2: Press Escape
  237 |     if (!closed) {
  238 |       await page.keyboard.press('Escape');
  239 |       await page.waitForTimeout(300);
  240 |       const modalGone = !(await page.locator('[role="dialog"]').isVisible().catch(() => false));
  241 |       if (modalGone) {
  242 |         closed = true;
  243 |         console.log('[4] Closed via Escape key');
  244 |       }
  245 |     }
  246 | 
  247 |     // Strategy 3: Click outside the modal (on backdrop)
  248 |     if (!closed) {
  249 |       const backdrop = page.locator('[class*="backdrop"], [class*="overlay"]').first();
  250 |       if (await backdrop.isVisible().catch(() => false)) {
  251 |         await backdrop.click({ position: { x: 5, y: 5 } });
  252 |         closed = true;
  253 |         console.log('[4] Closed via backdrop click');
  254 |       }
  255 |     }
  256 | 
  257 |     if (!closed) {
  258 |       console.warn('[4] Could not confirm modal closure — taking screenshot');
  259 |       await page.screenshot({ path: 'D:/PEAK/war-room/test-screenshots/vquil-composer-final.png' });
  260 |     }
  261 | 
  262 |     console.log(`[4] Email composer test complete. Modal confirmed closed: ${closed}`);
  263 |   });
  264 | 
  265 | });
  266 | 
```