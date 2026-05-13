"""
FacebookWorker — QThread worker for scraping Facebook via Selenium + BeautifulSoup.

Signals:
    progress(str)      — status messages displayed in status bar
    result_ready(dict) — emitted on success with counts
    error(str)        — emitted on failure with message

Note: Facebook aggressively blocks scrapers. This requires:
  - A logged-in Facebook session (cookies)
  - ChromeDriver installed
  - Slow scraping due to anti-bot measures
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from scraper_desktop import SupabaseClient

log = logging.getLogger("vquil")


class FacebookWorker(QThread):
    progress = Signal(str)
    result_ready = Signal(dict)
    error = Signal(str)

    def __init__(
        self,
        job_id: str,
        scrape_type: str,
        target: str,
        max_posts: int = 50,
        scrape_comments: bool = False,
        cookies_json: str = "",
        chromedriver_path: str = "",
    ):
        super().__init__()
        self.job_id = job_id
        self.scrape_type = scrape_type
        self.target = target.strip()
        self.max_posts = max_posts
        self.scrape_comments = scrape_comments
        self.cookies_json = cookies_json
        self.chromedriver_path = chromedriver_path
        self.db = SupabaseClient()
        self._cancelled = False

    def run(self):
        try:
            self._scrape()
        except Exception as e:
            log.exception("[FACEBOOK] Unexpected error in worker")
            self.error.emit(f"Unexpected error: {e}")

    def cancel(self):
        self._cancelled = True

    def _scrape(self):
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            from selenium.webdriver.chrome.service import Service
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            from selenium.common.exceptions import TimeoutException
            import bs4
        except ImportError as e:
            self.error.emit(f"Missing dependency: {e}. Run: pip install selenium beautifulsoup4")
            return

        if not self.cookies_json:
            self.error.emit("No Facebook session cookies provided. Add session in Sessions tab.")
            return

        self.progress.emit("Starting Chrome browser...")

        chrome_options = Options()
        chrome_options.add_argument("--headless=new")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--window-size=1920,1080")
        chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")

        driver = None
        try:
            service = Service(executable_path=self.chromedriver_path) if self.chromedriver_path else None
            driver = webdriver.Chrome(service=service, options=chrome_options)
            wait = WebDriverWait(driver, 15)

            # Load Facebook and inject cookies
            self.progress.emit("Logging into Facebook...")
            driver.get("https://facebook.com")
            time.sleep(2)

            try:
                cookies = json.loads(self.cookies_json)
                for cookie in cookies:
                    cookie.pop("sameSite", None)
                    driver.add_cookie(cookie)
                driver.refresh()
                time.sleep(3)
            except Exception as e:
                log.warning("[FACEBOOK] Cookie injection failed: %s", e)

            posts_found = 0
            comments_found = 0

            if self.scrape_type == "page":
                posts_found, comments_found = self._scrape_page(driver, wait)
            elif self.scrape_type == "group":
                posts_found, comments_found = self._scrape_group(driver, wait)
            else:
                self.error.emit(f"Unknown scrape type: {self.scrape_type}")
                return

            self.db.update(
                "facebook_scrape_jobs",
                {
                    "status": "completed",
                    "posts_found": posts_found,
                    "comments_found": comments_found,
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                },
                f"id=eq.{self.job_id}",
            )

            self.progress.emit(f"Done — {posts_found} posts, {comments_found} comments")
            self.result_ready.emit({
                "job_id": self.job_id,
                "posts_found": posts_found,
                "comments_found": comments_found,
            })

        except Exception as e:
            log.exception("[FACEBOOK] Scrape error")
            self.error.emit(f"Scrape error: {e}")
        finally:
            if driver:
                try:
                    driver.quit()
                except Exception:
                    pass

    def _scrape_page(self, driver, wait):
        self.progress.emit(f"Navigating to page: {self.target}...")
        url = self.target
        if not url.startswith("http"):
            url = f"https://www.facebook.com/{self.target}"

        driver.get(url)
        time.sleep(3)
        self._scroll_and_load(wait)

        posts_found = 0
        comments_found = 0

        soup = bs4.BeautifulSoup(driver.page_source, "html.parser")
        page_name = self.target

        # Extract page name
        name_el = soup.select_one("h1 span, h1 div")
        if name_el:
            page_name = name_el.get_text(strip=True)

        post_containers = soup.select("div[role='article'], div[data-ad-preview='message']")

        for container in post_containers[:self.max_posts]:
            if self._cancelled:
                break

            if posts_found >= self.max_posts:
                break

            self.progress.emit(f"  Processing post {posts_found + 1}/{self.max_posts}...")

            # Extract post text
            text_el = container.select_one("div[data-ad-preview='message'], span[dir='auto']")
            post_text = text_el.get_text(strip=True) if text_el else ""

            # Extract likes/reactions
            likes_el = container.select_one("span[aria-label*='like'], span[data-ad-preview='message']")
            likes = 0
            if likes_el:
                try:
                    likes = int("".join(filter(str.isdigit, likes_el.get_text())))
                except ValueError:
                    pass

            # Extract comments count
            comments_el = container.select_one("span[aria-label*='comment']")
            comments_count = 0
            if comments_el:
                try:
                    comments_count = int("".join(filter(str.isdigit, comments_el.get_text())))
                except ValueError:
                    pass

            # Extract shares
            shares = 0
            shares_el = container.select_one("span[aria-label*='share'], a[href*='/shares/view']")
            if shares_el:
                try:
                    shares = int("".join(filter(str.isdigit, shares_el.get_text())))
                except ValueError:
                    pass

            # Extract permalink
            link_el = container.select_one("a[href*='/posts/'], a[href*='/photo/']")
            permalink = ""
            if link_el and link_el.get("href"):
                href = link_el["href"]
                permalink = href if href.startswith("http") else f"https://facebook.com{href}"

            post_record = self.db.insert("facebook_posts", {
                "job_id": self.job_id,
                "page_name": page_name,
                "post_text": post_text,
                "likes": likes,
                "comments_count": comments_count,
                "shares": shares,
                "reactions": 0,
                "permalink": permalink,
                "posted_at": None,
            })
            posts_found += 1

            # Scrape comments if enabled
            if self.scrape_comments and comments_count > 0:
                comment_count = self._scrape_comments_from_post(driver, permalink, self.job_id, post_record["id"])
                comments_found += comment_count

        return posts_found, comments_found

    def _scrape_group(self, driver, wait):
        self.progress.emit(f"Navigating to group: {self.target}...")
        url = self.target
        if not url.startswith("http"):
            url = f"https://www.facebook.com/groups/{self.target}"

        driver.get(url)
        time.sleep(3)
        self._scroll_and_load(wait)

        posts_found = 0
        comments_found = 0

        soup = bs4.BeautifulSoup(driver.page_source, "html.parser")
        post_containers = soup.select("div[role='article']")

        for container in post_containers[:self.max_posts]:
            if self._cancelled:
                break

            if posts_found >= self.max_posts:
                break

            self.progress.emit(f"  Processing post {posts_found + 1}/{self.max_posts}...")

            text_el = container.select_one("div[data-ad-preview='message']")
            post_text = text_el.get_text(strip=True) if text_el else ""

            post_record = self.db.insert("facebook_posts", {
                "job_id": self.job_id,
                "page_name": self.target,
                "post_text": post_text,
                "likes": 0,
                "comments_count": 0,
                "shares": 0,
                "reactions": 0,
                "permalink": "",
                "posted_at": None,
            })
            posts_found += 1

        return posts_found, comments_found

    def _scrape_comments_from_post(self, driver, permalink, job_id, post_id):
        if not permalink:
            return 0

        count = 0
        try:
            driver.get(permalink)
            time.sleep(2)
            soup = bs4.BeautifulSoup(driver.page_source, "html.parser")
            comment_els = soup.select("div[role='article'] ul li")

            for comment_el in comment_els[:10]:
                author_el = comment_el.select_one("h3 a, span a")
                body_el = comment_el.select_one("span[dir='auto']")
                author = author_el.get_text(strip=True) if author_el else ""
                body = body_el.get_text(strip=True) if body_el else ""
                if body:
                    self.db.insert("facebook_comments", {
                        "job_id": job_id,
                        "post_id": post_id,
                        "author": author,
                        "body": body,
                        "likes": 0,
                        "permalink": permalink,
                        "posted_at": None,
                    })
                    count += 1
        except Exception as e:
            log.warning("[FACEBOOK] Comment scraping failed for %s: %s", permalink, e)

        return count

    def _scroll_and_load(self, wait):
        """Scroll down to load more posts."""
        from selenium.webdriver.common.by import By
        from selenium.common.exceptions import TimeoutException

        last_height = 0
        for _ in range(5):
            if self._cancelled:
                break
            try:
                driver = wait._driver
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(2)
                new_height = driver.execute_script("return document.body.scrollHeight")
                if new_height == last_height:
                    break
                last_height = new_height
            except Exception:
                break
