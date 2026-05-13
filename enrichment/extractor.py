"""Extractor — pulls ALL raw text from every discovery node. No filtering."""
from __future__ import annotations
import time
import re
import logging
import requests
from typing import Optional

log = logging.getLogger("vquil")


class Extractor:
    """
    Extracts raw text from every discovered node.
    No filtering, no LLM — just raw content.
    """

    def __init__(self, cookies: dict | None = None, vpn: bool = False):
        self.cookies = cookies
        self.vpn = vpn

    # ── Private helpers ────────────────────────────────────────────────────────

    def _playwright_page(self, url: str, selectors: list[str] | None = None) -> str:
        """Use Playwright to extract DOM inner text from a page."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            return f"[PLAYWRIGHT_NOT_INSTALLED] {url}"

        selectors = selectors or ["body", "main", "[role='main']"]

        try:
            with sync_playwright() as p:
                browser_args = ["--no-sandbox", "--disable-setuid-sandbox"]
                if self.vpn:
                    browser_args.append(f"--proxy-server={self.vpn}")

                browser = p.chromium.launch(headless=True, args=browser_args)
                context = browser.contexts[0] if browser.contexts else browser.new_context()

                if self.cookies:
                    for name, value in self.cookies.items():
                        try:
                            domain = ".linkedin.com" if "linkedin.com" in url else ".instagram.com"
                            context.add_cookies([{
                                "name": name,
                                "value": value,
                                "domain": domain,
                                "path": "/",
                            }])
                        except Exception:
                            pass

                page = context.new_page()
                try:
                    page.goto(url, timeout=15000, wait_until="domcontentloaded")
                    page.wait_for_timeout(2000)

                    texts = []
                    for sel in selectors:
                        try:
                            el = page.query_selector(sel)
                            if el:
                                texts.append(el.inner_text() or "")
                        except Exception:
                            pass

                    return "\n".join(texts)[:5000]
                except Exception:
                    return f"[PLAYWRIGHT_ERROR] {url}"
                finally:
                    page.close()
                    browser.close()
        except Exception as e:
            return f"[PLAYWRIGHT_ERROR] {e}"

    def _playwright_page_html(self, url: str) -> str:
        """Return raw page HTML source (for regex extraction of meta tags, hrefs)."""
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            return ""
        try:
            with sync_playwright() as p:
                browser_args = ["--no-sandbox", "--disable-setuid-sandbox"]
                if self.vpn:
                    browser_args.append(f"--proxy-server={self.vpn}")
                browser = p.chromium.launch(headless=True, args=browser_args)
                context = browser.contexts[0] if browser.contexts else browser.new_context()
                page = context.new_page()
                try:
                    page.goto(url, timeout=15000, wait_until="domcontentloaded")
                    return page.content()[:10000]  # raw HTML
                finally:
                    page.close()
                    browser.close()
        except Exception:
            return ""

    def _requests_extract(self, url: str) -> str:
        """Lightweight extraction via requests (for Instagram)."""
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept-Language": "en-US,en;q=0.9",
            }
            resp = requests.get(url, headers=headers, timeout=10)
            resp.raise_for_status()

            # Try og:description meta tag first
            og_desc = re.search(
                r'<meta[^>]*property=["\']og:description["\'][^>]*content=["\']([^"\']+)["\']',
                resp.text,
            )
            if og_desc:
                return og_desc.group(1)

            # Strip HTML and return plain text
            text = re.sub(r'<[^>]+>', ' ', resp.text)
            text = re.sub(r'\s+', ' ', text).strip()
            return text[:3000]
        except Exception as e:
            return f"[REQUESTS_ERROR] {e}"

    # ── Public extractors ───────────────────────────────────────────────────────

    def extract_profile(self, url: str, platform: str) -> str:
        """Extract full profile bio and description."""
        try:
            if platform == "linkedin":
                return self._playwright_page(url, [
                    "[data-generate-unique-id='profile-actor-name']",
                    ".pv-text-details__left-item",
                    ".ph5",
                    "section.pv-top-card",
                    "div.pv-shared-text",
                ])
            else:
                return self._requests_extract(url)
        except Exception as e:
            return f"[EXTRACT_ERROR] {e}"

    def extract_post(self, url: str, platform: str) -> str:
        """Extract full post text."""
        try:
            if platform == "linkedin":
                return self._playwright_page(url, [
                    ".feed-shared-text",
                    ".feed-shared-update-v2",
                    "span.break-words",
                ])
            else:
                return self._requests_extract(url)
        except Exception as e:
            return f"[EXTRACT_ERROR] {e}"

    def extract_comment(self, url: str, platform: str) -> str:
        """Extract full comment text."""
        try:
            return self._playwright_page(url, [
                ".comments-comment-item",
                ".comments-post-comment",
                "div.comments-comment-item__content",
            ])
        except Exception as e:
            return f"[EXTRACT_ERROR] {e}"

    def extract_link(self, url: str) -> str:
        """Visit a URL and extract structured company intelligence.

        Uses raw HTML source for regex extraction (meta tags, href attributes).
        Uses DOM inner text for contact keyword scanning.
        """
        try:
            html = self._playwright_page_html(url)  # raw HTML for regex
            text = self._playwright_page(url)        # DOM text for contact keywords
        except Exception as e:
            return f"[EXTRACT_ERROR] {e}"

        parts = []

        # Company name from HTML meta tags
        og_site = re.search(r'<meta[^>]*property=["\']og:site_name["\'][^>]*content=["\']([^"\']+)["\']', html, re.I)
        if not og_site:
            og_site = re.search(r'<meta[^>]*content=["\']([^"\']+)["\'][^>]*property=["\']og:site_name["\']', html, re.I)
        if og_site:
            parts.append(f"Company: {og_site.group(1)}")
        else:
            title = re.search(r'<title[^>]*>([^<]+)</title>', html, re.I)
            if title:
                parts.append(f"Company: {title.group(1).strip()}")

        # About text from HTML meta tags
        og_desc = re.search(r'<meta[^>]*property=["\']og:description["\'][^>]*content=["\']([^"\']+)["\']', html, re.I)
        if not og_desc:
            og_desc = re.search(r'<meta[^>]*name=["\']description["\'][^>]*content=["\']([^"\']+)["\']', html, re.I)
        if og_desc:
            parts.append(f"About: {og_desc.group(1)}")

        # Contact hints from DOM text
        contact_keywords = ["contact", "about us", "about me", "pricing", "get in touch", "let's talk"]
        for kw in contact_keywords:
            idx = text.lower().find(kw)
            if idx != -1:
                snippet = text[max(0, idx-50):idx+150].strip()
                parts.append(f"Contact signal [{kw}]: {snippet}")
                break  # just first hit

        # Social links from HTML href attributes
        li_links = re.findall(r'href=["\']([^"\']*linkedin\.com/in/[^"\']*)["\']', html, re.I)
        if li_links:
            parts.append(f"LinkedIn profiles: {', '.join(li_links[:5])}")
        ig_links = re.findall(r'href=["\']([^"\']*instagram\.com/[^"\']*)["\']', html, re.I)
        ig_filtered = [l for l in ig_links if "/p/" not in l and "/reel/" not in l][:5]
        if ig_filtered:
            parts.append(f"Instagram profiles: {', '.join(ig_filtered)}")
        twitter = re.findall(r'href=["\']([^"\']*twitter\.com/[^"\']*)["\']', html, re.I)
        if twitter:
            parts.append(f"Twitter profiles: {', '.join(twitter[:3])}")

        parts.append(f"Page text: {text[:3000]}")
        return "\n".join(parts)

    def extract_tagged_account(self, url: str, platform: str) -> str:
        """Visit a tagged account profile."""
        return self.extract_profile(url, platform)

    def extract_all(self, nodes: dict) -> dict[str, str]:
        """Extract text from all nodes. Returns node_id -> raw_text."""
        results = {}
        for node_id, node in nodes.items():
            try:
                if node.node_type.value == "profile":
                    text = self.extract_profile(node.url, node.platform)
                elif node.node_type.value == "post":
                    text = self.extract_post(node.url, node.platform)
                elif node.node_type.value == "comment":
                    text = self.extract_comment(node.url, node.platform)
                elif node.node_type.value == "link":
                    text = self.extract_link(node.url)
                elif node.node_type.value == "tagged_account":
                    text = self.extract_tagged_account(node.url, node.platform)
                else:
                    text = ""
                results[node_id] = text
                node.raw_text = text
                log.info("[EXTRACT] %s -> %d chars", node_id, len(text))
                time.sleep(0.3)
            except Exception as e:
                log.warning("[EXTRACT] Failed %s: %s", node_id, e)
                results[node_id] = ""
        return results
