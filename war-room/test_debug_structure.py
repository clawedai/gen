"""Debug: Check New Deal form structure and kebab positioning"""

from pathlib import Path
from playwright.sync_api import sync_playwright

screenshots_dir = Path("D:/PEAK/war-room/test_screenshots")
screenshots_dir.mkdir(exist_ok=True)

def screenshot(page, name):
    path = screenshots_dir / f"debug2_{name}.png"
    page.screenshot(path=str(path), full_page=True)
    print(f"  [SCREENSHOT] {path}")

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        # Login
        page.goto("https://war-room-phi.vercel.app/login", wait_until="networkidle")
        page.wait_for_timeout(1000)
        page.query_selector_all('input[type="password"]')[0].fill("mishra01")
        page.get_by_role("button", name="Enter War Room").click()
        page.wait_for_timeout(3000)

        # Campaigns
        page.get_by_role("link", name="Campaigns").click()
        page.wait_for_timeout(2000)

        # ========== DEBUG KEBAY MENU ==========
        print("\n=== DEBUG: KEBAY MENU POSITION ===")
        kebab_buttons = []
        for btn in page.query_selector_all("tbody button"):
            if btn.inner_text().strip() == "" and len(btn.query_selector_all("svg")) > 0:
                kebab_buttons.append(btn)

        if kebab_buttons:
            kebab = kebab_buttons[0]
            bbox = kebab.bounding_box()
            print(f"Kebab bbox: {bbox}")

            kebab.click()
            page.wait_for_timeout(1000)
            screenshot(page, "kebab_open")

            # Get ALL visible elements and their positions
            print("\nAll visible elements with text 'Pause' or 'Complete':")
            for text in ["Pause", "Complete", "Start", "Delete", "Edit", "Duplicate"]:
                try:
                    elements = page.get_by_text(text, exact=False).all()
                    for el in elements:
                        if el.is_visible():
                            bbox2 = el.bounding_box()
                            style = el.get_attribute("style") or ""
                            rect = el.evaluate("el => { const r = el.getBoundingClientRect(); return {top: r.top, left: r.left, width: r.width, height: r.height}; }")
                            tag = el.tag_name
                            cls = el.get_attribute("class") or ""
                            parent = el.evaluate("el => el.parentElement ? el.parentElement.tagName + '.' + el.parentElement.className.split(' ')[0] : 'none'")
                            print(f"  '{text}': tag={tag} class={cls[:60]} visible={el.is_visible()}")
                            print(f"    parent={parent} rect={rect}")
                except Exception as e:
                    print(f"  Error for '{text}': {e}")

            # Also look for any element with a transform property (likely a dropdown)
            print("\nLooking for transformed elements (likely dropdowns):")
            result = page.evaluate("""() => {
                const all = document.querySelectorAll('*');
                const transformed = [];
                for (const el of all) {
                    const style = window.getComputedStyle(el);
                    if (style.transform !== 'none' && style.position === 'absolute') {
                        const rect = el.getBoundingClientRect();
                        if (rect.width > 0 && rect.height > 0) {
                            const children = Array.from(el.querySelectorAll('button, a, [role="menuitem"], [role="option"]')).map(c => ({
                                tag: c.tagName,
                                text: c.innerText.trim().substring(0, 30),
                                role: c.getAttribute('role')
                            }));
                            if (children.length > 0) {
                                transformed.push({
                                    tag: el.tagName,
                                    class: el.className.substring(0, 50),
                                    rect: {top: rect.top, left: rect.left, width: rect.width, height: rect.height},
                                    children: children
                                });
                            }
                        }
                    }
                }
                return transformed;
            }""")
            print(f"Transformed elements: {len(result)}")
            for item in result:
                print(f"  {item}")

            # Press Escape to close menu
            page.keyboard.press("Escape")
            page.wait_for_timeout(500)

        # ========== DEBUG NEW DEAL FORM ==========
        print("\n=== DEBUG: NEW DEAL FORM ===")
        new_deal_btn = page.get_by_role("button", name="New Deal")
        new_deal_btn.click()
        page.wait_for_timeout(2000)
        screenshot(page, "new_deal_opened")

        # Get ALL input-like elements
        print("\nAll input-like elements after clicking New Deal:")
        for tag in ["input", "textarea", "select", "[contenteditable]", "div[role='textbox']"]:
            if tag == "[contenteditable]":
                elements = page.query_selector_all(f"div{tag}")
            else:
                elements = page.query_selector_all(tag)
            visible = [e for e in elements if e.is_visible()]
            if visible:
                print(f"  {tag}: {len(visible)} visible")
                for e in visible[:5]:
                    ph = e.get_attribute("placeholder") or ""
                    name = e.get_attribute("name") or ""
                    id = e.get_attribute("id") or ""
                    cls = e.get_attribute("class") or ""
                    role = e.get_attribute("role") or ""
                    txt = e.inner_text().strip()[:30]
                    print(f"    class={cls[:60]} role={role} ph='{ph}' name={name} id={id} text='{txt}'")

        # Also check what the sidebar/panel looks like
        print("\nLooking for sidebar/panel elements:")
        result = page.evaluate("""() => {
            const all = document.querySelectorAll('*');
            const panels = [];
            for (const el of all) {
                const cls = el.className || '';
                const tag = el.tagName;
                const rect = el.getBoundingClientRect();
                const style = window.getComputedStyle(el);
                if ((cls.toString().includes('sidebar') || cls.toString().includes('drawer') || cls.toString().includes('panel') || cls.toString().includes('right') || style.position === 'fixed') && rect.width > 100 && rect.height > 100) {
                    if (style.display !== 'none' && style.visibility !== 'hidden') {
                        const text = el.innerText.trim().substring(0, 200);
                        const children = Array.from(el.querySelectorAll('input, textarea, select, button')).map(c => ({
                            tag: c.tagName,
                            type: c.type,
                            name: c.name,
                            placeholder: c.placeholder,
                            role: c.role,
                            text: c.innerText.trim().substring(0, 30)
                        }));
                        panels.push({
                            tag: tag,
                            class: cls.toString().substring(0, 80),
                            rect: {w: Math.round(rect.width), h: Math.round(rect.height), x: Math.round(rect.left), y: Math.round(rect.top)},
                            children: children,
                            text: text
                        });
                    }
                }
            }
            return panels;
        }""")
        print(f"Panels found: {len(result)}")
        for panel in result:
            print(f"  {panel['tag']} class={panel['class']} rect={panel['rect']}")
            print(f"  Children: {panel['children']}")
            print(f"  Text: {panel['text'][:100]}")

        # ========== DEBUG CREATE CAMPAIGN ==========
        print("\n=== DEBUG: CREATE CAMPAIGN ===")
        # Close New Deal first
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)

        screenshot(page, "before_create_campaign")
        create_btn = page.get_by_role("button", name="Create Campaign")
        create_btn_bbox = create_btn.bounding_box()
        print(f"Create Campaign button bbox: {create_btn_bbox}")

        create_btn.click()
        page.wait_for_timeout(2000)
        screenshot(page, "after_create_campaign")

        # Check URL and body text
        print(f"URL after click: {page.url}")
        body = page.evaluate("document.body.innerText")
        print(f"Body contains 'New Campaign': {'New Campaign' in body}")
        print(f"Body contains 'Campaign Name': {'Campaign Name' in body}")
        print(f"Body contains 'Channel': {'Channel' in body}")
        print(f"Body preview: {body[:500]}")

        # Check for dialog
        dialogs = page.query_selector_all('[role="dialog"], [role="alertdialog"]')
        print(f"Dialogs found: {len(dialogs)}")
        for dlg in dialogs:
            print(f"  Dialog visible={dlg.is_visible()} text={dlg.inner_text()[:100]}")

        browser.close()

if __name__ == "__main__":
    run()
