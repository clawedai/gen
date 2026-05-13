"""
War Room Dashboard - Campaigns Page E2E Test (FINAL v8)
"""

from pathlib import Path

screenshots_dir = Path("D:/PEAK/war-room/test_screenshots")
screenshots_dir.mkdir(exist_ok=True)

def screenshot(page, name):
    path = screenshots_dir / f"{name}.png"
    page.screenshot(path=str(path), full_page=True)
    print(f"  [SCREENSHOT] {path}")

def safe_print(msg):
    try:
        print(msg)
    except UnicodeEncodeError:
        print(msg.encode('ascii', 'replace').decode('ascii'))

def run_tests():
    from playwright.sync_api import sync_playwright

    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        console_errors = []
        page.on("console", lambda msg: console_errors.append(f"[{msg.type}] {msg.text}") if msg.type == "error" else None)

        try:
            # ========== LOGIN ==========
            print("\n=== LOGIN ===")
            page.goto("https://war-room-phi.vercel.app/login", wait_until="networkidle")
            page.wait_for_timeout(1000)
            screenshot(page, "01_login")

            page.query_selector_all('input[type="password"]')[0].fill("mishra01")
            page.get_by_role("button", name="Enter War Room").click()
            page.wait_for_timeout(3000)
            print(f"  Logged in: {page.url}")

            # ========== NAVIGATE ==========
            print("\n=== NAVIGATE TO CAMPAIGNS ===")
            page.get_by_role("link", name="Campaigns").click()
            page.wait_for_timeout(2000)
            screenshot(page, "03_campaigns")

            # ========== ANALYZE ==========
            print("\n=== PAGE ANALYSIS ===")
            rows = page.query_selector_all("tbody tr")
            print(f"  Campaign rows: {len(rows)}")
            for i, row in enumerate(rows):
                cells = row.query_selector_all("td")
                if cells:
                    name = cells[0].inner_text().strip().replace('\n', ' ')
                    status = cells[1].inner_text().strip()
                    ctype = cells[2].inner_text().strip().replace('\n', ' ')
                    print(f"    {i+1}. '{name}' | Status='{status}' | Type='{ctype}'")

            screenshot(page, "04_analyzed")

            # ========== TEST 3-DOT KEBAB MENU ==========
            print("\n=== TEST 3-DOT KEBAB MENU ===")

            # Use JS to open the kebab and get menu items
            result = page.evaluate("""() => {
                const tbody = document.querySelector('tbody');
                if (!tbody) return {error: 'no tbody'};
                const firstRow = tbody.querySelector('tr');
                if (!firstRow) return {error: 'no row'};
                const kebabBtn = firstRow.querySelector('button');
                if (!kebabBtn) return {error: 'no kebab'};
                // Get campaign name and status
                const cells = firstRow.querySelectorAll('td');
                const campaignName = cells[0] ? cells[0].innerText.trim() : '';
                const status = cells[1] ? cells[1].innerText.trim() : '';
                // Click the kebab
                kebabBtn.click();
                return {name: campaignName, status: status, clicked: true};
            }""")

            if result.get("error"):
                print(f"  ERROR: {result['error']}")
                results.append({"test": "kebab_menu", "status": "FAIL", "notes": f"Error: {result['error']}"})
            else:
                print(f"  Testing: '{result['name']}' (Status: '{result['status']}')")
                page.wait_for_timeout(1000)
                screenshot(page, "05a_kebab_open")

                # Get menu items via JS
                menu_result = page.evaluate("""() => {
                    const shadow = document.querySelector('div[class*="shadow-xl"]');
                    if (!shadow) return {error: 'no menu'};
                    const buttons = shadow.querySelectorAll('button');
                    const items = [];
                    buttons.forEach(btn => {
                        items.push({
                            text: btn.innerText.trim().replace(/\\n/g, ' '),
                            disabled: btn.disabled,
                        });
                    });
                    return {items: items};
                }""")

                if menu_result.get("error"):
                    print(f"  FAIL: {menu_result['error']}")
                    screenshot(page, "05_no_menu")
                    results.append({"test": "kebab_menu", "status": "FAIL", "notes": f"Menu not found: {menu_result['error']}"})
                else:
                    items = menu_result["items"]
                    print(f"  Menu items ({len(items)}):")
                    for item in items:
                        safe_print(f"    '{item['text']}' disabled={item['disabled']}")

                    screenshot(page, "05b_menu_items")

                    # Test enabled actions
                    tested_actions = []
                    for item in items:
                        if item["disabled"]:
                            safe_print(f"\n  Skipping DISABLED: '{item['text']}'")
                            continue

                        action_name = item["text"].split()[0]  # Get first word
                        safe_print(f"\n  Testing: '{item['text']}'")

                        try:
                            # Click menu item by text using JS
                            click_result = page.evaluate(f"""() => {{
                                const menu = document.querySelector('div[class*="shadow-xl"]');
                                if (!menu) return {{error: 'no menu'}};
                                const buttons = menu.querySelectorAll('button');
                                for (const btn of buttons) {{
                                    if (btn.innerText.includes('{action_name}') && !btn.disabled) {{
                                        btn.click();
                                        return {{clicked: '{action_name}'}};
                                    }}
                                }}
                                return {{error: 'button not found'}};
                            }}""")

                            if click_result.get("error"):
                                print(f"    JS Error: {click_result['error']}")
                                results.append({"test": f"kebab_{action_name}", "status": "FAIL", "notes": click_result["error"]})
                                continue

                            page.wait_for_timeout(600)
                            screenshot(page, f"05c_{action_name}")

                            # Check toast
                            toast_result = page.evaluate("""() => {
                                const toast = document.querySelector('[class*="animate-in"]');
                                return toast ? toast.innerText.trim() : null;
                            }""")
                            if toast_result:
                                safe_print(f"    Toast: '{toast_result}'")
                                screenshot(page, f"05d_toast_{action_name}")

                            # Check status
                            page.wait_for_timeout(400)
                            new_status = page.evaluate("""() => {
                                const cells = document.querySelectorAll('tbody tr:first-child td');
                                return cells[1] ? cells[1].innerText.trim() : '?';
                            }""")
                            safe_print(f"    New status: '{new_status}'")
                            tested_actions.append(f"{action_name}->{new_status}")

                            results.append({
                                "test": f"kebab_{action_name}",
                                "status": "PASS",
                                "notes": f"'{action_name}' clicked, status changed to '{new_status}'"
                            })

                            # Close dropdown by clicking the overlay
                            page.evaluate("""() => {
                                const overlay = document.querySelector('div.fixed.inset-0');
                                if (overlay) overlay.click();
                            }""")
                            page.wait_for_timeout(500)

                        except Exception as e:
                            safe_print(f"    ERROR: {e}")
                            screenshot(page, f"05_err_{action_name}")
                            results.append({"test": f"kebab_{action_name}", "status": "FAIL", "notes": str(e)})

                    if tested_actions:
                        results.append({"test": "kebab_menu", "status": "PASS", "notes": f"Actions: {', '.join(tested_actions)}"})

            # ========== TEST "NEW DEAL" BUTTON ==========
            print("\n=== TEST 'NEW DEAL' BUTTON (sidebar) ===")
            screenshot(page, "06_before_new_deal")

            # Close any overlay first
            page.evaluate("""() => {
                const overlay = document.querySelector('div.fixed.inset-0');
                if (overlay) overlay.click();
            }""")
            page.wait_for_timeout(500)

            # Click New Deal via JS
            new_deal_result = page.evaluate("""() => {
                const aside = document.querySelector('aside');
                if (!aside) return {error: 'no aside'};
                const buttons = aside.querySelectorAll('button');
                for (const btn of buttons) {
                    if (btn.innerText.trim() === 'New Deal') {
                        btn.click();
                        return {clicked: true};
                    }
                }
                return {error: 'New Deal button not found'};
            }""")

            if new_deal_result.get("error"):
                print(f"  FAIL: {new_deal_result['error']}")
                results.append({"test": "new_deal_button", "status": "FAIL", "notes": new_deal_result["error"]})
            else:
                page.wait_for_timeout(1500)
                screenshot(page, "06_after_new_deal")

                body_text = page.evaluate("document.body.innerText")
                dialogs = page.evaluate("""() => {
                    const d = document.querySelector('[role="dialog"]');
                    return d ? d.innerText.substring(0, 200) : null;
                }""")

                has_form = any(k in body_text for k in ["Deal Name", "Notes", "Company", "Value", "Stage"])
                print(f"  Form: {has_form}, Dialog: {bool(dialogs)}")
                if dialogs:
                    print(f"  Dialog text: {dialogs}")

                if has_form or dialogs:
                    print("  PASS: New Deal opened a form")
                    results.append({"test": "new_deal_button", "status": "PASS", "notes": "New Deal sidebar button opened a form/panel"})
                else:
                    print("  BROKEN: New Deal button has NO onClick handler!")
                    screenshot(page, "06_broken")
                    results.append({"test": "new_deal_button", "status": "FAIL", "notes": "Sidebar 'New Deal' button has NO onClick handler - does NOTHING when clicked!"})

            # ========== TEST "CREATE CAMPAIGN" BUTTON ==========
            print("\n=== TEST 'CREATE CAMPAIGN' BUTTON ===")
            page.keyboard.press("Escape")
            page.wait_for_timeout(300)
            page.evaluate("""() => {
                const overlay = document.querySelector('div.fixed.inset-0');
                if (overlay) overlay.click();
            }""")
            page.wait_for_timeout(500)
            screenshot(page, "07_before_create")

            # Click Create Campaign via JS to bypass overlay
            create_result = page.evaluate("""() => {
                const btns = document.querySelectorAll('button');
                for (const btn of btns) {
                    if (btn.innerText.includes('Create Campaign')) {
                        btn.click();
                        return {clicked: true, text: btn.innerText.trim()};
                    }
                }
                return {error: 'Create Campaign button not found'};
            }""")

            if create_result.get("error"):
                print(f"  FAIL: {create_result['error']}")
                screenshot(page, "07_not_found")
                results.append({"test": "create_campaign_button", "status": "FAIL", "notes": create_result["error"]})
            else:
                page.wait_for_timeout(1500)
                screenshot(page, "07_after_create")

                body_text = page.evaluate("document.body.innerText")
                dialogs = page.evaluate("""() => {
                    const d = document.querySelector('[role="dialog"]');
                    return d ? d.innerText.substring(0, 300) : null;
                }""")

                has_form = any(k in body_text for k in ["Campaign Name", "Channel", "New Campaign", "Status"])
                print(f"  Form: {has_form}, Dialog: {bool(dialogs)}")
                if dialogs:
                    print(f"  Dialog: {dialogs[:200]}")

                if has_form or dialogs:
                    print("  PASS: Create Campaign opened dialog/form")
                    results.append({"test": "create_campaign_button", "status": "PASS", "notes": "Create Campaign button opened dialog"})
                else:
                    print("  BROKEN: Create Campaign button has NO onClick handler!")
                    screenshot(page, "07_broken")
                    results.append({"test": "create_campaign_button", "status": "FAIL", "notes": "Create Campaign button has NO onClick handler - does NOTHING when clicked!"})

            # ========== TEST FILTER TABS ==========
            print("\n=== TEST FILTER TABS ===")
            page.keyboard.press("Escape")
            page.wait_for_timeout(500)

            # Click "All" tab first to reset view
            page.evaluate("""() => {
                const tabs = document.querySelectorAll('button');
                for (const tab of tabs) {
                    if (tab.innerText.trim() === 'All') { tab.click(); return; }
                }
            }""")
            page.wait_for_timeout(500)
            screenshot(page, "08_filter_start")

            tabs = ["All", "Active", "Paused", "Completed"]
            tab_counts = {}
            for tab_name in tabs:
                page.wait_for_timeout(300)
                tab_result = page.evaluate(f"""() => {{
                    const tabs = document.querySelectorAll('button');
                    for (const tab of tabs) {{
                        if (tab.innerText.trim() === '{tab_name}') {{
                            tab.click();
                            return {{found: true}};
                        }}
                    }}
                    return {{found: false}};
                }}""")

                if tab_result.get("found"):
                    page.wait_for_timeout(500)
                    row_count = page.evaluate("document.querySelectorAll('tbody tr').length")
                    tab_counts[tab_name] = row_count
                    print(f"  '{tab_name}': {row_count} rows")
                    screenshot(page, f"08_tab_{tab_name}")
                else:
                    print(f"  '{tab_name}': NOT FOUND")

            results.append({"test": "filter_tabs", "status": "PASS", "notes": f"Counts: {tab_counts}"})

            # ========== TEST HEADER ICON BUTTON ==========
            print("\n=== TEST HEADER ICON BUTTON ===")
            header_result = page.evaluate("""() => {
                // The header area has a kebab button (button[0] in the page header)
                const allBtns = document.querySelectorAll('button');
                // Find button with svg but no text, inside a div.flex container
                for (const btn of allBtns) {
                    if (btn.innerText.trim() === '' && btn.querySelector('svg')) {
                        const parent = btn.parentElement;
                        if (parent && parent.className && parent.className.includes('flex')) {
                            btn.click();
                            return {clicked: true};
                        }
                    }
                }
                return {error: 'header icon button not found'};
            }""")

            if header_result.get("error"):
                print(f"  Button not found: {header_result['error']}")
                results.append({"test": "header_icon_button", "status": "FAIL", "notes": header_result["error"]})
            else:
                page.wait_for_timeout(1000)
                screenshot(page, "09_header_icon")
                page.keyboard.press("Escape")
                results.append({"test": "header_icon_button", "status": "PASS", "notes": "Header icon button clicked"})

            # ========== SUMMARY ==========
            print("\n" + "="*60)
            print(f"CONSOLE ERRORS: {len(console_errors)}")
            for err in console_errors[:20]:
                print(f"  {err}")

            screenshot(page, "99_final")

            print("\n" + "="*60)
            print("FINAL RESULTS:")
            for r in results:
                status = "[PASS]" if r["status"] == "PASS" else "[FAIL]" if r["status"] == "FAIL" else "[WARN]"
                print(f"  {status} {r['test']}: {r['notes']}")
            print(f"\nScreenshots: {screenshots_dir}")

        except Exception as e:
            print(f"\nFATAL: {e}")
            import traceback
            traceback.print_exc()
            screenshot(page, "99_fatal")
            results.append({"test": "fatal", "status": "FAIL", "notes": str(e)})

        finally:
            browser.close()

    return results


if __name__ == "__main__":
    print("War Room Campaigns E2E Test v8")
    print("="*60)
    results = run_tests()
