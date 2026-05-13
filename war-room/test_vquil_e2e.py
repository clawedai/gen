"""
War Room Vquil E2E Test — async Playwright + Claude vision.
Based on _vision_agent.py pattern (no skill runner, no timeout).
"""
import asyncio
import base64
import json
import os
import sys
import re
import httpx

sys.path.insert(0, "src")

SCREENSHOTS_DIR = "D:/PEAK/war-room/test_vquil_screenshots"
BASE_URL = "http://localhost:3000"
PASSWORD = "mishra01"


def _log(msg: str):
    s = str(msg)
    print(s[:300])
    try:
        with open("D:/PEAK/war-room/test_vquil_log.txt", "a", encoding="utf-8") as f:
            f.write(s + "\n")
    except Exception:
        pass


async def call_vision(image_b64: str, prompt: str) -> str:
    """Call Claude Sonnet via codemax proxy for vision analysis."""
    api_key = os.environ.get("ANTHROPIC_AUTH_TOKEN", "")
    if not api_key:
        try:
            settings = json.load(open("C:/Users/HP/.claude/settings.json"))
            api_key = settings.get("env", {}).get("ANTHROPIC_AUTH_TOKEN", "")
        except Exception:
            pass

    if not api_key:
        return "NO_API_KEY"

    proxy_url = "https://api.codemax.pro/v1/messages"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
    }
    payload = {
        "model": "claude-sonnet-4-20250514",
        "max_tokens": 4096,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": image_b64}},
                {"type": "text", "text": prompt},
            ],
        }],
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(proxy_url, headers=headers, json=payload)
        if resp.status_code != 200:
            return f"ERROR {resp.status_code}: {resp.text[:200]}"
        data = resp.json()
        for block in data.get("content", []):
            if block.get("type") == "text":
                return block["text"]
        return str(data.get("content", data))[:500]


async def screenshot(page, name: str) -> str:
    """Take a screenshot and return base64 encoded image."""
    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
    path = f"{SCREENSHOTS_DIR}/{name}.png"
    await page.screenshot(path=path, full_page=True)
    _log(f"  [SCREENSHOT] {path}")
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


async def analyze_with_vision(page, name: str, prompt: str) -> str:
    """Take screenshot (skip vision if no API key)."""
    await screenshot(page, name)
    return "[screenshot taken — vision skipped]"


async def main():
    os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
    open("D:/PEAK/war-room/test_vquil_log.txt", "w").close()

    _log("=" * 60)
    _log("WAR ROOM VQUIL E2E TEST")
    _log("=" * 60)

    from playwright.async_api import async_playwright

    all_console_messages = []
    def global_console_handler(msg):
        all_console_messages.append(f"[{msg.type}] {msg.text}")

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,
            channel="chrome",
            args=["--disable-blink-features=AutomationControlled"],
        )
        ctx = await browser.new_context(viewport={"width": 1920, "height": 1080})
        page = await ctx.new_page()
        await page.set_viewport_size({"width": 1920, "height": 1080})
        page.on("console", global_console_handler)

        try:
            # ========== STEP 1: LOGIN ==========
            _log("\n=== STEP 1: LOGIN ===")
            await page.goto(f"{BASE_URL}/login", wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(2)

            # Vision: analyze login page
            vision_result = await analyze_with_vision(page, "01_login",
                "Describe this login page. Is there a password input field? What does it look like?")
            _log(f"  Vision: {vision_result[:200]}")

            await page.fill('input[type="password"]', PASSWORD)
            await page.keyboard.press("Enter")
            await asyncio.sleep(3)

            # Wait for navigation away from login
            await page.wait_for_function(
                "() => !window.location.pathname.includes('/login')",
                timeout=15000,
            )
            await asyncio.sleep(2)
            _log(f"  On: {page.url}")

            # ========== STEP 2: CHECK SIDEBAR ==========
            _log("\n=== STEP 2: SIDEBAR ===")
            await screenshot(page, "02_sidebar")

            # Vision: analyze sidebar
            vision_result = await analyze_with_vision(page, "02_sidebar_vision",
                "Describe the sidebar navigation. List ALL navigation items visible (text labels). Is there a 'Leads' link? Is there a bell/notification icon?")
            _log(f"  Vision: {vision_result[:300] if vision_result != '[no API key]' else '[no API key - skipped]'}")

            # Check for Leads nav
            leads_link = await page.query_selector('a[href="/leads"]')
            if leads_link:
                _log("  [OK] 'Leads' nav link found")
            else:
                _log("  [MISSING] 'Leads' nav link NOT found")

            # Check bell icon
            bell_btns = await page.query_selector_all("button")
            bell_count = 0
            for b in bell_btns:
                aria = await b.get_attribute("aria-label") or ""
                title = await b.get_attribute("title") or ""
                if "notif" in aria.lower() or "notif" in title.lower():
                    bell_count += 1
            _log(f"  Bell/notification buttons: {bell_count}")

            # ========== STEP 3: PIPELINE / CONTACTS ==========
            _log("\n=== STEP 3: PIPELINE PAGE ===")
            await page.click('a[href="/contacts"]', timeout=5000)
            await page.wait_for_selector("text=Pipeline", timeout=10000)
            await asyncio.sleep(3)  # Wait for data to load

            await screenshot(page, "03_pipeline")

            # Vision: analyze pipeline page
            vision_result = await analyze_with_vision(page, "03_pipeline_vision",
                """Describe this Pipeline page. List ALL the stage tab names visible at the top (e.g. New, Opened, Replied, etc).
Also describe the table columns visible. How many deal rows are visible in the screenshot?""")
            _log(f"  Vision: {vision_result[:500]}")

            # Count stage tabs
            stage_names = ["New", "Opened", "Replied", "Qualified", "Opportunity", "Booked", "All"]
            tabs_found = []
            for stage in stage_names:
                tab = await page.query_selector(f'text="{stage}"')
                if tab:
                    tabs_found.append(stage)
            _log(f"  Stage tabs found: {', '.join(tabs_found)}")

            # Count deal rows
            rows = await page.query_selector_all("tbody tr")
            _log(f"  Deal rows: {len(rows)}")

            # ========== STEP 4: STAGE SELECTOR ==========
            _log("\n=== STEP 4: STAGE SELECTOR ===")
            # Find stage badge/selector buttons (colored pill buttons with stage names)
            stage_btns = await page.query_selector_all("tbody button")
            if stage_btns:
                _log(f"  Stage buttons in tbody: {len(stage_btns)}")
                # Click first one
                await stage_btns[0].click(force=True)
                await asyncio.sleep(1)
                await screenshot(page, "04_stage_dropdown")
                _log("  Stage dropdown clicked")
            else:
                _log("  No stage buttons found in tbody")

            # ========== STEP 5: LEADS PAGE ==========
            _log("\n=== STEP 5: LEADS PAGE ===")
            await page.click('a[href="/leads"]', timeout=5000)
            await page.wait_for_selector("text=Leads", timeout=10000)
            # Wait for email buttons to appear (data must load from API)
            try:
                await page.wait_for_selector('button:has-text("Email")', timeout=12000)
            except Exception:
                pass
            await asyncio.sleep(1)

            await screenshot(page, "05_leads")

            # Count rows and email buttons
            lead_rows = await page.query_selector_all("tbody tr")
            email_btns = await page.query_selector_all('button:has-text("Email")')
            _log(f"  Lead rows: {len(lead_rows)}")
            _log(f"  Email buttons: {len(email_btns)}")

            # ========== STEP 6: EMAIL COMPOSER ==========
            _log("\n=== STEP 6: EMAIL COMPOSER ===")
            email_text_count = await page.locator('button:has-text("Email")').count()
            _log(f"  'Email' buttons on page: {email_text_count}")

            if email_text_count > 0:
                email_btn = page.locator('button:has-text("Email")').first
                btn_is_visible = await email_btn.is_visible()
                _log(f"  First Email button visible: {btn_is_visible}")

                if btn_is_visible:
                    await email_btn.scroll_into_view_if_needed()
                    await asyncio.sleep(0.3)

                    # Use page.evaluate click for reliable React event triggering
                    result = await page.evaluate("""
                        () => {
                            const btns = [...document.querySelectorAll('button')];
                            const btn = btns.find(b => b.textContent.trim() === 'Email');
                            if (btn) { btn.click(); return 'clicked'; }
                            return 'not found';
                        }
                    """)
                    _log(f"  Click result: {result}")
                    await asyncio.sleep(2)  # Wait for modal to render

                    # Check for composer elements
                    loc = page.locator
                    modal_found = (
                        await loc('[data-testid="composer-modal"]').count() > 0 or
                        await loc('button:has-text("Send Email")').count() > 0
                    )
                    has_subject = await loc('input[type="text"]').count() > 0
                    has_textarea = await loc('textarea').count() > 0
                    has_send = await loc('button:has-text("Send Email")').count() > 0
                    has_intel = await loc('p:has-text("Lead Intel")').count() > 0
                    _log(f"  Modal: {modal_found} | subject:{has_subject} textarea:{has_textarea} send:{has_send} intel:{has_intel}")

                    # Check console errors (excluding expected 404 for Next.js asset)
                    app_errors = [m for m in all_console_messages if '[error]' in m and 'DEBUG' not in m and 'Failed to load resource' not in m]
                    if app_errors:
                        _log(f"  App errors: {app_errors[:3]}")

                    if has_subject and has_textarea:
                        await loc('input[type="text"]').first.fill("Test Subject from E2E")
                        _log("  Subject filled")
                        await loc('textarea').first.fill("This is a test email body from the E2E test.")
                        _log("  Body filled")
                    else:
                        _log("  Modal not rendered — skipping form fill")

                    await screenshot(page, "06_composer")
                    await page.keyboard.press("Escape")
                    await asyncio.sleep(1)
                else:
                    _log("  Email button not visible — skipping")
            else:
                _log("  [SKIP] No Email buttons found")

            # ========== STEP 7: NOTIFICATION BELL ==========
            _log("\n=== STEP 7: NOTIFICATION BELL ===")
            # Use page.locator which is more reliable than query_selector_all for this
            bell_btn = page.locator('button[aria-label="Notifications"]')
            bell_count = await bell_btn.count()
            _log(f"  Bell button (aria-label=Notifications): {bell_count}")

            if bell_count == 0:
                # Fallback: look for Bell icon button
                bell_btn = page.locator('button[title="Notifications"]')
                bell_count = await bell_btn.count()
                _log(f"  Bell button (title=Notifications): {bell_count}")

            if bell_count == 0:
                # Fallback: look for any button with "Notifications" text
                notif_btns = page.locator('button').filter(has_text=re.compile("Notification", re.IGNORECASE))
                bell_count = await notif_btns.count()
                _log(f"  Bell button (text contains Notification): {bell_count}")
                if bell_count > 0:
                    bell_btn = notif_btns.first

            if bell_count > 0:
                bell_is_visible = await bell_btn.is_visible()
                _log(f"  Bell visible: {bell_is_visible}")
                if bell_is_visible:
                    await bell_btn.scroll_into_view_if_needed()
                    await bell_btn.click(force=True)
                    _log("  Bell clicked")
                    await asyncio.sleep(1.5)
                    await screenshot(page, "07_notifications")

                    # Vision: analyze notification panel
                    vision_result = await analyze_with_vision(page, "07_notifications_vision",
                        "Describe the notification panel/dropdown. What notifications are shown? Are there any 'Reply received' notifications with stage assignment dropdowns?")
                    _log(f"  Vision: {vision_result[:400]}")

                    # Check if the notification panel rendered
                    panel_notif_count = await page.locator('text=Notifications').count()
                    _log(f"  'Notifications' text nodes found: {panel_notif_count}")

                    # Look for the panel content
                    panel_items = await page.locator('text=No notifications yet').count()
                    _log(f"  'No notifications yet' found: {panel_items}")
                else:
                    _log("  Bell button exists but not visible — possibly off-screen")
            else:
                _log("  [INFO] Bell button not found by selector, taking screenshot anyway")
                await screenshot(page, "07_notifications")

            # ========== FINAL ==========
            _log("\n" + "=" * 60)
            _log("E2E TEST COMPLETE")
            _log("Screenshots saved to: " + SCREENSHOTS_DIR)
            _log("Log saved to: D:/PEAK/war-room/test_vquil_log.txt")
            _log("=" * 60)

        finally:
            await asyncio.sleep(3)
            await ctx.close()
            await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
