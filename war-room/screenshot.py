import asyncio
from playwright.async_api import async_playwright
import os

async def main():
    output_path = "D:/PEAK/war-room/screenshot.png"
    # Remove old screenshot if it exists
    if os.path.exists(output_path):
        os.remove(output_path)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            # Directly set the auth cookie to bypass login
            extra_http_headers={}
        )

        # Bypass login by directly setting the auth cookie
        await context.add_cookies([{
            'name': 'war_room_auth',
            'value': 'authenticated',
            'domain': '127.0.0.1',
            'path': '/',
        }])

        page = await context.new_page()

        # Log all console messages
        def log_console(msg):
            print(f"[CONSOLE {msg.type}] {msg.text}")
        page.on("console", log_console)
        page.on("pageerror", lambda err: print(f"[PAGE ERROR] {err}"))

        print("Navigating directly to ICP Reports page (with auth cookie)...")
        response = await page.goto("http://127.0.0.1:3000/icp-reports", wait_until="networkidle", timeout=30000)
        print(f"Response status: {response.status if response else 'None'}")
        print(f"Current URL: {page.url}")

        # Wait for dynamic content to load
        print("Waiting for content to load...")
        await asyncio.sleep(5)

        # Take full page screenshot
        await page.screenshot(path=output_path, full_page=True)
        print(f"Screenshot saved to {output_path}")

        # Extract all visible text content
        body_text = await page.inner_text("body")
        print("\n=== PAGE TEXT CONTENT ===")
        print(body_text)

        # Get page title
        print("\n=== PAGE TITLE ===")
        print(await page.title())

        # Try to find any data-loaded containers
        print("\n=== DOM STRUCTURE HINTS ===")
        try:
            h1s = await page.query_selector_all("h1, h2, h3")
            for h in h1s:
                t = await h.inner_text()
                if t.strip():
                    print(f"  Heading: {t.strip()}")
        except Exception as e:
            print(f"  Error getting headings: {e}")

        # Look for numeric values near pipeline-related text
        print("\n=== NUMERIC VALUES ON PAGE ===")
        try:
            all_text_nodes = await page.evaluate('''() => {
                const walker = document.createTreeWalker(
                    document.body,
                    NodeFilter.SHOW_TEXT,
                    null,
                    false
                );
                const texts = [];
                let node;
                while (node = walker.nextNode()) {
                    const val = node.textContent.trim();
                    if (val && /\\d/.test(val) && val.length < 100) {
                        texts.push(val);
                    }
                }
                return texts;
            }''')
            for t in all_text_nodes:
                print(f"  '{t}'")
        except Exception as e:
            print(f"  Error: {e}")

        await browser.close()

asyncio.run(main())
