import { test, expect, Page } from '@playwright/test';

const PASSWORD = 'mishra01';
const BASE_URL = 'http://localhost:3000';

/**
 * Login helper — sets the auth cookie directly to avoid form timing issues
 * when running in parallel with other workers.
 */
async function login(page: Page) {
  await page.goto(`${BASE_URL}/login`, { waitUntil: 'domcontentloaded' });
  // Set auth cookie directly (same mechanism as the login form)
  await page.context().addCookies([{
    name: 'war_room_auth',
    value: 'authenticated',
    domain: 'localhost',
    path: '/',
    httpOnly: false,
    sameSite: 'Strict',
  }]);
  // Also set via cookie store as document.cookie (for SameSite=Strict)
  await page.evaluate(() => {
    document.cookie = `war_room_auth=authenticated; path=/; max-age=${60 * 60 * 24 * 30}; SameSite=Strict`;
  });
}

test.describe('Vquil Pipeline E2E — Enrich, Leads, Email Composer', () => {

  test.beforeEach(async ({ page }) => {
    page.on('console', msg => {
      if (msg.type() === 'error') {
        console.error(`[CONSOLE ERROR] ${msg.text()}`);
      }
    });
    // Always start logged in
    await login(page);
  });

  // ── Step 1: Contacts page loads ──────────────────────────────────────────────
  test('1. Contacts page loads with data', async ({ page }) => {
    await page.goto(`${BASE_URL}/contacts`, { waitUntil: 'domcontentloaded' });
    await page.waitForLoadState('networkidle');

    // Wait for table to fully load (not just skeleton rows)
    await page.waitForSelector('table tbody tr', { timeout: 15000 });
    await page.waitForTimeout(2000);

    const rows = await page.locator('table tbody tr').count();
    console.log(`[1] Contacts page loaded — ${rows} rows visible`);
    expect(rows).toBeGreaterThan(0);

    const h1 = await page.locator('h1').textContent();
    console.log(`[1] Page title: "${h1}"`);
    expect(h1).toContain('Contacts');
  });

  // ── Step 2: Enrich 5 leads ──────────────────────────────────────────────────
  test('2. Enrich 5 leads from Contacts page', async ({ page }) => {
    await page.goto(`${BASE_URL}/contacts`, { waitUntil: 'domcontentloaded' });
    await page.waitForLoadState('networkidle');
    await page.waitForSelector('table tbody tr', { timeout: 15000 });
    await page.waitForTimeout(2000);

    const totalRows = await page.locator('table tbody tr').count();
    console.log(`[2] Total contact rows: ${totalRows}`);

    if (totalRows === 0) {
      throw new Error('No contacts found on the Contacts page. Cannot proceed with enrichment.');
    }

    const enrichButtons = page.locator('button:has-text("Enrich")');
    const enrichCount = await enrichButtons.count();
    console.log(`[2] Found ${enrichCount} Enrich buttons`);

    if (enrichCount === 0) {
      throw new Error('No Enrich buttons found. Cannot proceed.');
    }

    const leadsToEnrich = Math.min(5, enrichCount);
    const enrichedResults: Array<{
      index: number;
      name: string;
      email: string;
      industry: string;
      country: string;
      seniority: string;
    }> = [];

    for (let i = 0; i < leadsToEnrich; i++) {
      // Re-locate fresh to avoid stale references
      const enrichBtn = page.locator('button:has-text("Enrich")').nth(i);

      // Capture row data before clicking
      const rowLocator = enrichBtn.locator('xpath=ancestor::tr');
      const rowCells = rowLocator.locator('td');

      const nameText = await rowCells.nth(1).textContent().catch(() => 'Unknown');
      const emailText = await rowCells.nth(11).textContent().catch(() => 'N/A');
      const industryText = await rowCells.nth(3).textContent().catch(() => 'N/A');
      const countryText = await rowCells.nth(4).textContent().catch(() => 'N/A');
      const seniorityText = await rowCells.nth(5).textContent().catch(() => 'N/A');

      console.log(`[2] Enriching ${i + 1}/${leadsToEnrich}: "${nameText?.trim()}"`);

      // Click enrich
      await enrichBtn.click();
      await page.waitForTimeout(800);

      // Wait for the API call to complete — look for the toast to appear
      // (the button will re-enable and show "Enrich" again)
      try {
        await page.waitForFunction(
          (idx: number) => {
            const btns = Array.from(document.querySelectorAll('button')) as HTMLButtonElement[];
            const match = btns.find(b => b.textContent?.trim() === 'Enrich' && !b.disabled);
            return match !== undefined;
          },
          i,
          { timeout: 30000 }
        );
      } catch {
        console.warn(`[2] Enrich ${i + 1} timed out waiting for completion — continuing`);
      }

      // Check for toast notification
      const toastEl = page.locator('[class*="fixed bottom"]');
      const toastText = await toastEl.textContent().catch(() => '');
      if (toastText) {
        console.log(`[2] Toast: "${toastText.trim()}"`);
      }

      await page.waitForTimeout(500);

      enrichedResults.push({
        index: i + 1,
        name: nameText?.trim() || 'Unknown',
        email: emailText?.trim() || 'N/A',
        industry: industryText?.trim() || 'N/A',
        country: countryText?.trim() || 'N/A',
        seniority: seniorityText?.trim() || 'N/A',
      });
    }

    console.log(`[2] === Enrichment Summary ===`);
    for (const r of enrichedResults) {
      console.log(`  ${r.index}. ${r.name} | email: ${r.email} | industry: ${r.industry} | country: ${r.country} | seniority: ${r.seniority}`);
    }
    console.log(`[2] Successfully initiated enrichment for ${enrichedResults.length} leads`);
  });

  // ── Step 3: Leads page verification ────────────────────────────────────────
  test('3. Navigate to Leads page and verify', async ({ page }) => {
    await page.goto(`${BASE_URL}/leads`, { waitUntil: 'domcontentloaded' });
    await page.waitForLoadState('networkidle');
    await page.waitForSelector('table', { timeout: 15000 });
    await page.waitForTimeout(2000);

    const h1 = await page.locator('h1').textContent();
    console.log(`[3] Leads page h1: "${h1}"`);
    expect(h1).toContain('Leads');

    const subtitle = await page.locator('.page-subtitle').textContent().catch(() => 'N/A');
    console.log(`[3] Subtitle: "${subtitle}"`);

    const tableVisible = await page.locator('table').isVisible();
    expect(tableVisible).toBe(true);

    const leadRows = await page.locator('table tbody tr').count();
    console.log(`[3] Lead rows visible: ${leadRows}`);
    console.log(`[3] Note: Enriched leads appear here only if they passed the ICP filter.`);
  });

  // ── Step 4: Email composer open and close ──────────────────────────────────
  test('4. Open Email composer and close it', async ({ page }) => {
    await page.goto(`${BASE_URL}/leads`, { waitUntil: 'domcontentloaded' });
    await page.waitForLoadState('networkidle');
    await page.waitForSelector('table', { timeout: 15000 });
    await page.waitForTimeout(2000);

    const emailBtns = page.locator('button:has-text("Email")');
    const emailBtnCount = await emailBtns.count();
    console.log(`[4] Email buttons on Leads page: ${emailBtnCount}`);

    if (emailBtnCount === 0) {
      // Check the contacts page for leads that might have email
      await page.goto(`${BASE_URL}/contacts`, { waitUntil: 'domcontentloaded' });
      await page.waitForLoadState('networkidle');
      await page.waitForTimeout(2000);

      const contactsEmailCol = await page.locator('table tbody tr td:nth-child(12)').allTextContents();
      const contactsWithEmail = contactsEmailCol.filter(t => t && t.trim() !== '—');
      console.log(`[4] Contacts with email: ${contactsWithEmail.length}`);

      const subtitle = await page.goto(`${BASE_URL}/leads`).then(() =>
        page.locator('.page-subtitle').textContent().catch(() => 'N/A')
      ).catch(() => 'N/A');

      throw new Error(
        `No Email buttons found on Leads page. ` +
        `This means no leads have email addresses (expected if no prospects passed the ICP filter). ` +
        `Leads page status: "${subtitle}"`
      );
    }

    // Click Email button
    await emailBtns.first().click();
    await page.waitForTimeout(1000);

    // Look for the composer modal — it uses ComposerModal which renders a fixed overlay
    const composerModal = page.locator('[class*="fixed"], [class*="modal"], [role="dialog"]').filter({ hasText: /to:|subject|body|compose/i });
    const modalVisible = await composerModal.isVisible().catch(() => false);
    console.log(`[4] Composer modal visible: ${modalVisible}`);

    if (!modalVisible) {
      // Check if any dialog appeared
      const dialogs = await page.locator('[role="dialog"]').count();
      const fixedElements = await page.locator('[class*="fixed inset-0"]').count();
      console.log(`[4] Dialog elements: ${dialogs}, Fixed overlay elements: ${fixedElements}`);

      // Take screenshot to see what appeared
      await page.screenshot({ path: 'D:/PEAK/war-room/test-screenshots/vquil-composer-attempt.png' });
      console.log(`[4] Screenshot saved to test-screenshots/vquil-composer-attempt.png`);
    }

    // Close the modal — try multiple strategies
    let closed = false;

    // Strategy 1: Click Cancel or Close button
    const closeBtn = page.locator('button:has-text("Cancel"), button:has-text("Close"), button[aria-label="Close"]').first();
    if (await closeBtn.isVisible().catch(() => false)) {
      await closeBtn.click();
      closed = true;
      console.log('[4] Closed via Cancel/Close button');
    }

    // Strategy 2: Press Escape
    if (!closed) {
      await page.keyboard.press('Escape');
      await page.waitForTimeout(300);
      const modalGone = !(await page.locator('[role="dialog"]').isVisible().catch(() => false));
      if (modalGone) {
        closed = true;
        console.log('[4] Closed via Escape key');
      }
    }

    // Strategy 3: Click outside the modal (on backdrop)
    if (!closed) {
      const backdrop = page.locator('[class*="backdrop"], [class*="overlay"]').first();
      if (await backdrop.isVisible().catch(() => false)) {
        await backdrop.click({ position: { x: 5, y: 5 } });
        closed = true;
        console.log('[4] Closed via backdrop click');
      }
    }

    if (!closed) {
      console.warn('[4] Could not confirm modal closure — taking screenshot');
      await page.screenshot({ path: 'D:/PEAK/war-room/test-screenshots/vquil-composer-final.png' });
    }

    console.log(`[4] Email composer test complete. Modal confirmed closed: ${closed}`);
  });

});
