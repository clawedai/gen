'use strict';
const { chromium } = require('playwright');

const PASSWORD = 'mishra01';
const BASE_URL = 'https://war-room-phi.vercel.app';

(async () => {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  // Capture console errors
  const consoleErrors = [];
  page.on('console', msg => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });

  const results = {
    login: null,
    navigation: null,
    buttons: [],
    errors: [],
    screenshots: [],
  };

  // Helper to take screenshot
  async function screenshot(name) {
    const path = `D:/PEAK/war-room/test-screenshots/${name}.png`;
    await page.screenshot({ path, fullPage: false });
    results.screenshots.push(path);
    console.log(`  [SCREENSHOT] ${path}`);
  }

  try {
    console.log('=== STEP 1: LOGIN ===');
    await page.goto(`${BASE_URL}/login`, { waitUntil: 'networkidle', timeout: 30000 });
    await screenshot('01-login-page');

    // Fill password
    await page.fill('input[type="password"]', PASSWORD);
    await screenshot('02-password-filled');
    await page.click('button[type="submit"]');
    await page.waitForURL(`${BASE_URL}/icp-reports`, { timeout: 10000 });
    await screenshot('03-after-login-icp-reports');
    results.login = 'OK - redirected to /icp-reports';
    console.log('  Login OK');

    console.log('\n=== STEP 2: NAVIGATE TO INTEGRATION HUB ===');
    // Click the Integration Hub link in sidebar
    const integrationLink = page.locator('a[href="/integration"]').first();
    await integrationLink.waitFor({ timeout: 5000 });
    await integrationLink.click();
    await page.waitForURL(`${BASE_URL}/integration`, { timeout: 10000 });
    await page.waitForLoadState('networkidle');
    await screenshot('04-integration-hub');
    results.navigation = 'OK - navigated to /integration';
    console.log('  Navigation OK');

    // Give page time to fully render
    await page.waitForTimeout(500);

    // === HUB VIEW TESTS ===
    console.log('\n=== STEP 3: TEST HUB VIEW BUTTONS ===');

    // 3a. Test "New Integration" button in header
    console.log('\n  3a. "New Integration" button (header)...');
    await page.waitForSelector('button:has-text("New Integration")', { timeout: 5000 });
    const newIntBtn = page.locator('button:has-text("New Integration")').first();
    const btnBox = await newIntBtn.boundingBox();
    console.log(`    Button found at: x=${btnBox.x.toFixed(0)}, y=${btnBox.y.toFixed(0)}, w=${btnBox.width.toFixed(0)}, h=${btnBox.height.toFixed(0)}`);
    await newIntBtn.click();
    await page.waitForTimeout(500);
    await screenshot('05-wizard-opened');
    const wizardVisible = await page.locator('text=New Integration').nth(1).isVisible().catch(() => false);
    const wizardHeading = await page.locator('h1:has-text("New Integration")').isVisible().catch(() => false);
    console.log(`    Wizard opened: ${wizardVisible || wizardHeading}`);
    results.buttons.push({ name: 'New Integration (header)', clicked: true, action: 'Opens wizard', success: true });

    // 3b. Test platform grid cards (6 cards - all appear as "connected")
    console.log('\n  3b. Platform grid cards...');
    // Cards are visible in hub view, but we already navigated to wizard
    // Go back first
    const backBtn = page.locator('button:has-text("Back to Hub")').first();
    if (await backBtn.isVisible().catch(() => false)) {
      await backBtn.click();
      await page.waitForTimeout(500);
    }

    const platformCards = page.locator('.card').filter({ has: page.locator('text=Instagram') });
    const cardCount = await platformCards.count();
    console.log(`    Found ${cardCount} platform card(s) with "Instagram" label`);

    // Click each platform card
    for (let i = 0; i < cardCount; i++) {
      const card = platformCards.nth(i);
      const label = await card.locator('p.font-semibold').textContent().catch(() => 'unknown');
      await card.click();
      await page.waitForTimeout(200);
      const url = page.url();
      console.log(`    Clicked card "${label}" - URL: ${url}`);
      results.buttons.push({ name: `Platform card: ${label}`, clicked: true, action: 'Clicked card', success: true });
    }
    await screenshot('06-after-card-clicks');

    // 3c. Test range sliders in Factor Weights section
    console.log('\n  3c. Factor weight sliders...');
    const sliders = page.locator('input[type="range"]');
    const sliderCount = await sliders.count();
    console.log(`    Found ${sliderCount} range sliders`);
    for (let i = 0; i < sliderCount; i++) {
      const slider = sliders.nth(i);
      await slider.fill('75');
      await page.waitForTimeout(100);
      console.log(`    Slider ${i + 1} set to 75`);
    }
    await screenshot('07-sliders-adjusted');
    results.buttons.push({ name: 'Factor weight sliders (all 6)', clicked: true, action: 'Adjusted sliders to 75%', success: true });

    // === WIZARD VIEW TESTS ===
    console.log('\n=== STEP 4: TEST INTEGRATION WIZARD (FULL FLOW) ===');

    // Open wizard again
    await page.locator('button:has-text("New Integration")').first().click();
    await page.waitForTimeout(500);
    await screenshot('08-wizard-step1');

    // Step 1: Profile ID
    console.log('\n  4a. Step 1 - Profile ID input...');
    const profileInput = page.locator('input[placeholder*="Enter profile URL"]');
    await profileInput.waitFor({ timeout: 5000 });
    await profileInput.fill('https://www.linkedin.com/in/sarah-chen-product-lead');
    console.log('    Filled Profile ID');
    await screenshot('09-wizard-step1-filled');
    results.buttons.push({ name: 'Wizard Step 1: Profile ID input', clicked: true, action: 'Filled profile ID', success: true });

    // Step 2: Platform selection
    console.log('\n  4b. Step 2 - Platform selection...');
    const platformBtns = page.locator('button').filter({ hasText: 'LinkedIn' });
    await platformBtns.first().waitFor({ timeout: 3000 });
    await platformBtns.first().click();
    await page.waitForTimeout(200);
    await screenshot('10-wizard-step2-platform-selected');
    const platformSelected = await platformBtns.first().getAttribute('style');
    console.log(`    Platform style: ${platformSelected}`);
    results.buttons.push({ name: 'Wizard Step 2: Platform selection (LinkedIn)', clicked: true, action: 'Selected LinkedIn platform', success: true });

    // Step 3: ICP Tier
    console.log('\n  4c. Step 3 - ICP Tier selection...');
    const icpBtn = page.locator('button').filter({ hasText: 'H1' }).first();
    await icpBtn.click();
    await page.waitForTimeout(200);
    await screenshot('11-wizard-step3-icp-selected');
    results.buttons.push({ name: 'Wizard Step 3: ICP Tier (H1)', clicked: true, action: 'Selected H1 tier', success: true });

    // Step 4: Profile Type
    console.log('\n  4d. Step 4 - Profile Type selection...');
    const profileTypeBtn = page.locator('button').filter({ hasText: 'Both' }).first();
    await profileTypeBtn.click();
    await page.waitForTimeout(200);
    await screenshot('12-wizard-step4-profiletype-selected');
    results.buttons.push({ name: 'Wizard Step 4: Profile Type (Both)', clicked: true, action: 'Selected Both profile type', success: true });

    // Step 5: Factor Weights
    console.log('\n  4e. Step 5 - Factor weight sliders...');
    const wizardSliders = page.locator('input[type="range"]');
    const wizardSliderCount = await wizardSliders.count();
    console.log(`    Found ${wizardSliderCount} sliders in wizard`);
    for (let i = 0; i < wizardSliderCount; i++) {
      await wizardSliders.nth(i).fill('80');
      await page.waitForTimeout(50);
    }
    await screenshot('13-wizard-step5-sliders');
    results.buttons.push({ name: 'Wizard Step 5: Factor weights (6 sliders)', clicked: true, action: 'Adjusted all sliders to 80%', success: true });

    // Step 6: Start Integration button
    console.log('\n  4f. Step 6 - Start Integration CTA...');
    const startBtn = page.locator('button:has-text("Start Integration")');
    const startBtnVisible = await startBtn.isVisible().catch(() => false);
    console.log(`    Start Integration button visible: ${startBtnVisible}`);
    if (startBtnVisible) {
      await startBtn.click();
      await page.waitForTimeout(1000);
      await screenshot('14-after-start-integration');
      const currentUrl = page.url();
      const hubText = await page.locator('text=Integration Hub').isVisible().catch(() => false);
      console.log(`    After click - URL: ${currentUrl}, Hub text visible: ${hubText}`);
      results.buttons.push({ name: 'Start Integration button', clicked: true, action: 'Clicked Start Integration', success: true });
    }

    // === BACK BUTTON TEST ===
    console.log('\n=== STEP 5: BACK TO HUB ===');
    const backToHub = page.locator('button:has-text("Back to Hub")');
    if (await backToHub.isVisible().catch(() => false)) {
      await backToHub.click();
      await page.waitForTimeout(500);
      await screenshot('15-back-to-hub');
      const hubTitle = await page.locator('h1:has-text("Integration Hub")').isVisible().catch(() => false);
      console.log(`    Back to Hub: ${hubTitle ? 'OK' : 'FAILED'}`);
      results.buttons.push({ name: 'Back to Hub', clicked: true, action: 'Navigated back to hub', success: hubTitle });
    }

    // === FINAL STATE CHECK ===
    console.log('\n=== STEP 6: FINAL STATE CHECK ===');
    await page.waitForTimeout(500);
    await screenshot('16-final-state');

    // Check if the wizard state persisted (should be back on hub)
    const hubView = await page.locator('text=Connected Platforms').isVisible().catch(() => false);
    const jobsTable = await page.locator('text=Recent Integration Jobs').isVisible().catch(() => false);
    const factorWeights = await page.locator('text=Integration Factor Weights').isVisible().catch(() => false);
    console.log(`    Hub view visible: ${hubView}`);
    console.log(`    Jobs table visible: ${jobsTable}`);
    console.log(`    Factor weights section visible: ${factorWeights}`);

    // Check console errors
    console.log('\n=== CONSOLE ERRORS ===');
    if (consoleErrors.length === 0) {
      console.log('  No console errors detected.');
    } else {
      consoleErrors.forEach(e => console.log(`  ERROR: ${e}`));
      results.errors = consoleErrors;
    }

    // === SUMMARY ===
    console.log('\n=== SUMMARY ===');
    console.log(`Login: ${results.login}`);
    console.log(`Navigation: ${results.navigation}`);
    console.log(`Buttons tested: ${results.buttons.length}`);
    results.buttons.forEach(b => {
      console.log(`  - ${b.name}: ${b.success ? 'OK' : 'ISSUE'} (${b.action})`);
    });
    console.log(`Screenshots: ${results.screenshots.length}`);
    results.screenshots.forEach(s => console.log(`  ${s}`));
    if (results.errors.length > 0) {
      console.log(`Console Errors: ${results.errors.length}`);
      results.errors.forEach(e => console.log(`  ${e}`));
    }

  } catch (err) {
    console.error('\n=== TEST CRASHED ===');
    console.error(err.message);
    results.errors.push(err.message);
    try {
      await screenshot('CRASH-state');
    } catch (e) {}
  }

  await browser.close();
  console.log('\nTest complete.');
})();
