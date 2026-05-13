"""
Vquil Scraper — PySide6 Desktop App

Run: python scraper_desktop.py

Requires:
    pip install PySide6 httpx instaloader playwright python-dotenv
    playwright install chromium
"""
from __future__ import annotations

import json
import logging
import os
import sys
import re
import time
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import httpx
import instaloader
from dotenv import load_dotenv
from enrichment import EnrichWorker
from enrichment.filter_engine import ICPConfig
from war_room_view import WarRoomView
import PySide6.QtWebEngineWidgets  # must be before QApplication

# ── File logger ───────────────────────────────────────────────────────────────
LOG_FILE = Path("D:/vquil/app.log")
_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
_handler.setFormatter(logging.Formatter("%(asctime)s  %(message)s"))
logging.basicConfig(
    level=logging.INFO,
    handlers=[
        _handler,
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("vquil")
log.info("[START] Logger ready")
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QTabWidget, QLineEdit, QPushButton, QLabel, QComboBox, QSpinBox,
    QCheckBox, QTextEdit, QTableWidget, QTableWidgetItem, QHeaderView,
    QMessageBox, QProgressBar, QGroupBox, QFormLayout, QScrollArea,
    QFrame, QSplitter, QButtonGroup, QRadioButton, QStatusBar,
    QStackedWidget, QSizePolicy, QGraphicsOpacityEffect, QInputDialog,
    QListWidget, QListWidgetItem,
)
from PySide6.QtCore import QThread, Signal, QTimer, Qt, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QFont, QDesktopServices, QColor
from PySide6.QtCore import QUrl

# ── Paths ──────────────────────────────────────────────────────────────────────

VQUIL_API_ENV = "D:/vquil-api/.env"
sys.path.insert(0, "D:/vquil-api")
sys.path.insert(0, "D:/vquil/scrapers")

# ── Load env ───────────────────────────────────────────────────────────────────

if os.path.exists(VQUIL_API_ENV):
    load_dotenv(VQUIL_API_ENV)

SUPABASE_URL = os.getenv("SUPABASE_URL", "https://xdhnbivgzzjtfmidgwlt.supabase.co")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
SUPABASE_PAT = os.getenv("SUPABASE_PAT", "")
SUPABASE_REF = "xdhnbivgzzjtfmidgwlt"  # Supabase project reference

# ── Supabase REST client (sync) ───────────────────────────────────────────────

class SupabaseClient:
    """Sync Supabase REST client using httpx."""

    def __init__(self):
        self.url = SUPABASE_URL
        self.key = SUPABASE_SERVICE_KEY

    def _headers(self) -> dict:
        return {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }

    def _url(self, table: str, params: str = "") -> str:
        base = f"{self.url}/rest/v1/{table}"
        return f"{base}?{params}" if params else base

    def select(self, table: str, select: str = "*", eq: str = "", order: str = "", limit: int = 0, offset: int = 0) -> list[dict]:
        params = [f"select={select}"]
        if eq:
            params.append(eq)
        if order:
            params.append(f"order={order}")
        if limit > 0:
            params.append(f"limit={limit}")
        if offset > 0:
            params.append(f"offset={offset}")
        url = self._url(table, "&".join(params))
        resp = httpx.get(url, headers=self._headers(), timeout=30)
        resp.raise_for_status()
        return resp.json() if resp.text else []

    def insert(self, table: str, data: dict) -> dict:
        url = self._url(table)
        resp = httpx.post(url, json=data, headers=self._headers(), timeout=30)
        resp.raise_for_status()
        result = resp.json() if resp.text else {}
        return result[0] if isinstance(result, list) else result

    def update(self, table: str, data: dict, eq: str) -> list[dict]:
        url = self._url(table, eq)
        resp = httpx.patch(url, json=data, headers=self._headers(), timeout=30)
        resp.raise_for_status()
        return resp.json() if resp.text else []

    def upsert(self, table: str, data: dict) -> dict:
        """Insert or update by name. Handles 409 conflict by falling back to update."""
        if "id" not in data and "name" in data:
            # Check if session already exists by name
            existing = self.select_one(table, f"name=eq.{data['name']}")
            if existing:
                data["id"] = existing["id"]

        url = self._url(table)
        headers = dict(self._headers())
        headers["Prefer"] = "resolution=merge-duplicates"

        try:
            resp = httpx.post(url, json=data, headers=headers, timeout=30)
            resp.raise_for_status()
            result = resp.json() if resp.text else {}
            return result[0] if isinstance(result, list) else result
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 409 and "name" in data:
                # Conflict — session exists. Use PATCH to update instead.
                headers2 = dict(self._headers())
                patch_url = self._url(table, f"name=eq.{data['name']}")
                patch_resp = httpx.patch(patch_url, json=data, headers=headers2, timeout=30)
                patch_resp.raise_for_status()
                return patch_resp.json() if patch_resp.text else {}
            raise

    def delete(self, table: str, eq: str) -> bool:
        url = self._url(table, eq)
        resp = httpx.delete(url, headers=self._headers(), timeout=30)
        return resp.status_code in (200, 204)

    def select_one(self, table: str, eq: str) -> Optional[dict]:
        results = self.select(table, eq=f"{eq}&limit=1")
        return results[0] if results else None

    def ddl(self, sql: str) -> dict:
        """Run DDL/DML via Supabase management API."""
        url = f"https://api.supabase.com/v1/projects/{SUPABASE_REF}/database/query"
        try:
            resp = httpx.post(
                url,
                json={"query": sql},
                headers={
                    "Authorization": f"Bearer {SUPABASE_PAT}",
                    "Content-Type": "application/json",
                    "User-Agent": "vquil-scraper/1.0",
                },
                timeout=30,
            )
            if resp.status_code in (200, 201):
                return {"ok": True, "data": resp.text}
            else:
                return {"ok": False, "error": f"HTTP {resp.status_code}: {resp.text}"}
        except Exception as e:
            return {"ok": False, "error": str(e)}


# ── GraphQL Scraper (sync, direct) ───────────────────────────────────────────

_COMMENTS_HASH = "97b41c52301f77ce508f55e66d17620e"
_REPLIES_HASH = "51fdd02b67508306ad4484ff574a0b62"

_SPAM_HANDLES = {
    "instagram", "facebook", "meta", "twitter", "linkedin",
    "salesforce", "hubspot", "hunter_io", "apollo_io", "clayhq",
    "lemlist", "instantly.ai", "smartlead", "phantombuster",
    "warmerai", "saleshandy", "outreach.ly",
    "reoon", "snov_io", "kashe", "clearbit", "techsales",
    "test", "admin", "support", "team", "hello", "info",
    "noreply", "no.reply", "official", "bot",
}


def _is_valid_username(username: str) -> bool:
    u = username.strip().lower()
    if not u or len(u) > 30 or len(u) < 2:
        return False
    return not any(spam in u for spam in _SPAM_HANDLES)


def _relative_time(days: int) -> str:
    if days == 0: return "today"
    elif days == 1: return "1d"
    elif days < 7: return f"{days}d"
    elif days < 30: return f"{days // 7}w"
    elif days < 365: return f"{days // 30}mo"
    return f"{days // 365}y"


def _parse_shortcode(post_url: str) -> str:
    m = re.search(r'instagram\.com/(?:p|reel|tv)/([^/?]+)', post_url)
    if not m:
        raise ValueError(f"Invalid Instagram URL: {post_url}")
    return m.group(1)


class InstagramScraperSync:
    """Sync Instagram comment scraper using instaloader."""

    def __init__(self, cookie_dict: dict, lookback_days: int = 7):
        self.lookback_days = lookback_days
        self.L = instaloader.Instaloader()
        self._load_session(cookie_dict)

    def _load_session(self, cookie_dict: dict) -> None:
        self.L.context.load_session("vquil_scraper", cookie_dict)
        user = self.L.test_login()
        if not user:
            raise RuntimeError("Session load failed — cookies may be expired")

    def _fetch(self, shortcode: str, first: int = 50, after: str = None) -> dict:
        vars_dict = {"shortcode": shortcode, "first": first}
        if after:
            vars_dict["after"] = after
        params = {
            "query_hash": _COMMENTS_HASH,
            "variables": json.dumps(vars_dict, separators=(",", ":")),
        }
        resp = self.L.context._session.post(
            "https://www.instagram.com/graphql/query/",
            data=params, allow_redirects=False,
        )
        data = resp.json()
        if data.get("status") != "ok":
            raise RuntimeError(f"GraphQL error: {data}")
        return data

    def _fetch_replies(self, comment_id: str, first: int = 50, after: str = None) -> dict:
        vars_dict = {"comment_id": comment_id, "first": first}
        if after:
            vars_dict["after"] = after
        params = {
            "query_hash": _REPLIES_HASH,
            "variables": json.dumps(vars_dict, separators=(",", ":")),
        }
        resp = self.L.context._session.post(
            "https://www.instagram.com/graphql/query/",
            data=params, allow_redirects=False,
        )
        data = resp.json()
        if data.get("status") != "ok":
            raise RuntimeError(f"Replies GraphQL error: {data}")
        return data

    def _get_post_ts(self, shortcode: str) -> int:
        try:
            post = instaloader.Post.from_shortcode(self.L.context, shortcode)
            return int(post.date_utc.timestamp())
        except Exception:
            return int(datetime.now(timezone.utc).timestamp())

    def _within_window(self, ts: int, post_ts: int) -> bool:
        if not ts or not post_ts:
            return True
        return post_ts <= ts <= post_ts + (self.lookback_days * 86400)

    def scrape(self, post_url: str, lookback_days: int = 7, max_comments: int = None) -> tuple[list, dict]:
        """
        Scrape all comments/replies from a post.
        Returns (comments_list, post_meta_dict).
        """
        self.lookback_days = lookback_days
        shortcode = _parse_shortcode(post_url)
        post_ts = self._get_post_ts(shortcode)

        # Get post metadata
        try:
            post_obj = instaloader.Post.from_shortcode(self.L.context, shortcode)
            post_meta = {
                "caption": post_obj.caption or "",
                "likes": post_obj.likes,
                "comments_count": post_obj.comments,
                "posted_at": post_obj.date_utc.isoformat(),
            }
        except Exception:
            post_meta = {"caption": "", "likes": 0, "comments_count": 0, "posted_at": None}

        all_comments: list[dict] = []
        seen_ids: set[str] = set()

        # Parent comments
        cursor = None
        while True:
            data = self._fetch(shortcode, first=50, after=cursor)
            media = data.get("data", {}).get("shortcode_media") or {}
            edges = media.get("edge_media_to_parent_comment", {}).get("edges", [])
            page_info = media.get("edge_media_to_parent_comment", {}).get("page_info", {})
            if not edges:
                break
            for edge in edges:
                node = edge.get("node", {})
                text = (node.get("text") or "").strip()
                if not text:
                    continue
                ts = node.get("created_at")
                if ts and not self._within_window(ts, post_ts):
                    continue
                username = (node.get("owner") or {}).get("username", "unknown")
                if not _is_valid_username(username):
                    continue
                cid = str(node.get("id") or "")
                if cid in seen_ids:
                    continue
                seen_ids.add(cid)
                all_comments.append({
                    "commenter_username": username,
                    "commenter_profile_url": f"https://instagram.com/{username}/",
                    "comment_text": text[:2000],
                    "comment_likes": node.get("edge_liked_by", {}).get("count", 0),
                    "is_reply": False,
                    "parent_username": None,
                    "commented_at": datetime.fromtimestamp(ts, tz=timezone.utc).isoformat() if ts else None,
                    "shortcode": shortcode,
                    "ig_comment_id": cid,
                    "post_url": post_url,
                })
            if not page_info.get("has_next_page"):
                break
            cursor = page_info.get("end_cursor")
            if not cursor:
                break
            time.sleep(random.uniform(0.5, 0.8))

        # Replies
        for parent in all_comments:
            if not parent["ig_comment_id"]:
                continue
            reply_cursor = None
            while True:
                try:
                    data = self._fetch_replies(parent["ig_comment_id"], first=50, after=reply_cursor)
                except Exception:
                    break
                edges = data.get("data", {}).get("comment", {}).get("edge_threaded_comments", {}).get("edges", [])
                page_info = data.get("data", {}).get("comment", {}).get("edge_threaded_comments", {}).get("page_info", {})
                if not edges:
                    break
                for edge in edges:
                    node = edge.get("node", {})
                    text = (node.get("text") or "").strip()
                    if not text:
                        continue
                    ts = node.get("created_at")
                    if ts and not self._within_window(ts, post_ts):
                        continue
                    username = (node.get("owner") or {}).get("username", "unknown")
                    if not _is_valid_username(username):
                        continue
                    cid = str(node.get("id") or "")
                    if cid in seen_ids:
                        continue
                    seen_ids.add(cid)
                    all_comments.append({
                        "commenter_username": username,
                        "commenter_profile_url": f"https://instagram.com/{username}/",
                        "comment_text": text[:2000],
                        "comment_likes": node.get("edge_liked_by", {}).get("count", 0),
                        "is_reply": True,
                        "parent_username": parent["commenter_username"],
                        "commented_at": datetime.fromtimestamp(ts, tz=timezone.utc).isoformat() if ts else None,
                        "shortcode": shortcode,
                        "ig_comment_id": cid,
                        "post_url": post_url,
                    })
                if not page_info.get("has_next_page"):
                    break
                reply_cursor = page_info.get("end_cursor")
                if not reply_cursor:
                    break
                time.sleep(random.uniform(0.3, 0.5))

        # Apply max_comments cap
        if max_comments is not None:
            all_comments = all_comments[:max_comments]

        return all_comments, post_meta


# ── Scrape Worker Thread ──────────────────────────────────────────────────────

class ScrapeWorker(QThread):
    progress = Signal(str)        # status message
    result_ready = Signal(dict)  # job result dict
    error = Signal(str)          # error message

    def __init__(self, job_id: str, tech: str, post_url: str,
                 lookback_days: int, max_comments: int | None,
                 vpn: bool, cookies: dict | None):
        super().__init__()
        self.job_id = job_id
        self.tech = tech
        self.post_url = post_url
        self.lookback_days = lookback_days
        self.max_comments = max_comments
        self.vpn = vpn
        self.cookies = cookies
        self.db = SupabaseClient()

    def run(self):
        try:
            self.progress.emit("Starting scrape...")
            log.info("[WORKER] Starting scrape | job=%s tech=%s url=%s", self.job_id[:8], self.tech, self.post_url)
            shortcode = _parse_shortcode(self.post_url)

            # Store post record
            post_record = self.db.insert("instagram_posts", {
                "job_id": self.job_id,
                "shortcode": shortcode,
                "post_url": self.post_url,
                "post_text": "",
                "posted_at": None,
                "likes": 0,
                "comments_count": 0,
                "platform": "instagram",
            })
            log.info("[WORKER] Post record created | post_id=%s", post_record["id"][:8])

            comments_found = 0
            replies_found = 0

            if self.tech == "graphql":
                if self.vpn:
                    log.info("[WORKER] GraphQL + VPN = not supported")
                    self.error.emit("GraphQL mode does not support VPN. Use Browser Agent.")
                    return
                if not self.cookies:
                    log.info("[WORKER] No cookies provided for GraphQL")
                    self.error.emit("No session cookies provided for GraphQL mode.")
                    return

                log.info("[WORKER] Initializing GraphQL scraper...")
                self.progress.emit("Scraping comments via GraphQL...")
                scraper = InstagramScraperSync(self.cookies, self.lookback_days)
                comments, post_meta = scraper.scrape(
                    self.post_url, self.lookback_days, self.max_comments
                )
                log.info("[WORKER] Scraped %d comments from post | caption_len=%d likes=%d",
                         len(comments), len(post_meta.get("caption","")), post_meta.get("likes",0))

                # Update post metadata
                self.db.update("instagram_posts", {
                    "post_text": post_meta.get("caption", ""),
                    "likes": post_meta.get("likes", 0),
                    "comments_count": len(comments),
                    "posted_at": post_meta.get("posted_at"),
                }, eq=f"id=eq.{post_record['id']}")

                log.info("[WORKER] Storing %d comments to DB...", len(comments))
                for c in comments:
                    self.db.insert("instagram_post_comments", {
                        "job_id": self.job_id,
                        "post_id": post_record["id"],
                        "commenter_username": c["commenter_username"],
                        "commenter_profile_url": c["commenter_profile_url"],
                        "commenter_follower_count": None,
                        "comment_text": c["comment_text"],
                        "comment_likes": c["comment_likes"],
                        "is_reply": c["is_reply"],
                        "parent_username": c["parent_username"],
                        "parent_comment_id": None,
                        "commented_at": c["commented_at"],
                        "platform": "instagram",
                    })
                    if c["is_reply"]:
                        replies_found += 1
                    else:
                        comments_found += 1

                    # Throttle DB writes
                    time.sleep(0.05)

                log.info("[WORKER] All %d comments stored | comments=%d replies=%d",
                         len(comments), comments_found, replies_found)

            elif self.tech == "browser":
                self.progress.emit("Browser scraping not implemented in this version.")
                self.error.emit("Browser Agent not yet implemented. Use GraphQL mode.")
                return

            # Mark job complete
            self.db.update("instagram_scrape_jobs", {
                "status": "completed",
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "posts_found": 1,
                "comments_found": comments_found,
                "replies_found": replies_found,
            }, eq=f"id=eq.{self.job_id}")

            self.result_ready.emit({
                "job_id": self.job_id,
                "posts_found": 1,
                "comments_found": comments_found,
                "replies_found": replies_found,
            })
            self.progress.emit("Scrape complete!")

        except Exception as e:
            self.db.update("instagram_scrape_jobs", {
                "status": "failed",
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "error_message": str(e),
            }, eq=f"id=eq.{self.job_id}")
            self.error.emit(str(e))


# ── Monitor Worker Thread ────────────────────────────────────────────────────

class MonitorWorker(QThread):
    """Scrapes posts from an Instagram username and their comments."""
    progress = Signal(str)
    result_ready = Signal(dict)
    error = Signal(str)

    def __init__(self, job_id: str, username: str, tech: str,
                 post_days: int, max_posts: int, comment_days: int,
                 vpn: bool, cookies: dict | None):
        super().__init__()
        self.job_id = job_id
        self.username = username
        self.tech = tech
        self.post_days = post_days
        self.max_posts = max_posts
        self.comment_days = comment_days
        self.vpn = vpn
        self.cookies = cookies
        self.db = SupabaseClient()

    def run(self):
        try:
            self.progress.emit(f"Fetching posts from @{self.username}...")
            log.info("[MONITOR] Starting | job=%s user=%s post_days=%d max_posts=%d",
                     self.job_id[:8], self.username, self.post_days, self.max_posts)

            if self.tech == "graphql":
                if self.vpn:
                    self.error.emit("GraphQL mode does not support VPN. Use Browser Agent.")
                    return
                if not self.cookies:
                    self.error.emit("No session cookies provided for GraphQL mode.")
                    return

                # Initialize scraper
                scraper = InstagramScraperSync(self.cookies, self.comment_days)

                # Get profile posts using the same session
                self.progress.emit(f"Fetching posts from @{self.username}...")
                log.info("[MONITOR] Getting profile posts for %s", self.username)

                from datetime import timedelta
                cutoff = datetime.now(timezone.utc) - timedelta(days=self.post_days)
                posts = []
                total_posts = 0

                try:
                    profile = instaloader.Profile.from_username(scraper.L.context, self.username)
                    for post in profile.get_posts():
                        total_posts += 1
                        if self.max_posts > 0 and total_posts > self.max_posts:
                            break
                        if post.date_utc and post.date_utc > cutoff:
                            posts.append(post)
                            self.progress.emit(f"Found {len(posts)} qualifying posts...")
                except Exception as e:
                    log.info("[MONITOR] Failed to get posts: %s", e)
                    self.error.emit(f"Failed to fetch posts: {str(e)}")
                    return

                log.info("[MONITOR] Found %d posts in date range", len(posts))

                total_comments = 0
                total_replies = 0
                posts_stored = 0

                for i, post in enumerate(posts):
                    self.progress.emit(f"Scrape post {i+1}/{len(posts)}: {post.shortcode}")
                    log.info("[MONITOR] Scraping post %s", post.shortcode)

                    # Store post record
                    post_record = self.db.insert("instagram_posts", {
                        "job_id": self.job_id,
                        "shortcode": post.shortcode,
                        "post_url": f"https://www.instagram.com/p/{post.shortcode}/",
                        "post_text": post.caption or "",
                        "posted_at": post.date_utc.isoformat() if post.date_utc else None,
                        "likes": post.likes,
                        "comments_count": post.comments,
                        "platform": "instagram",
                    })
                    posts_stored += 1

                    # Scrape comments for this post
                    try:
                        comments, _ = scraper.scrape(
                            f"https://www.instagram.com/p/{post.shortcode}/",
                            self.comment_days,
                            None  # no cap per post
                        )

                        for c in comments:
                            self.db.insert("instagram_post_comments", {
                                "job_id": self.job_id,
                                "post_id": post_record["id"],
                                "commenter_username": c["commenter_username"],
                                "commenter_profile_url": c["commenter_profile_url"],
                                "commenter_follower_count": None,
                                "comment_text": c["comment_text"],
                                "comment_likes": c["comment_likes"],
                                "is_reply": c["is_reply"],
                                "parent_username": c["parent_username"],
                                "parent_comment_id": None,
                                "commented_at": c["commented_at"],
                                "platform": "instagram",
                            })
                            if c["is_reply"]:
                                total_replies += 1
                            else:
                                total_comments += 1
                            time.sleep(0.05)
                    except Exception as e:
                        log.info("[MONITOR] Error scraping comments for %s: %s", post.shortcode, e)

                log.info("[MONITOR] Done | posts=%d comments=%d replies=%d",
                         posts_stored, total_comments, total_replies)

                # Mark job complete
                self.db.update("instagram_scrape_jobs", {
                    "status": "completed",
                    "completed_at": datetime.now(timezone.utc).isoformat(),
                    "posts_found": posts_stored,
                    "comments_found": total_comments,
                    "replies_found": total_replies,
                }, eq=f"id=eq.{self.job_id}")

                self.result_ready.emit({
                    "job_id": self.job_id,
                    "posts_found": posts_stored,
                    "comments_found": total_comments,
                    "replies_found": total_replies,
                })
                self.progress.emit("Monitor scrape complete!")

            elif self.tech == "browser":
                self.error.emit("Browser Agent not yet implemented for monitoring.")
                return

        except Exception as e:
            log.info("[MONITOR] Error: %s", e)
            self.db.update("instagram_scrape_jobs", {
                "status": "failed",
                "completed_at": datetime.now(timezone.utc).isoformat(),
                "error_message": str(e),
            }, eq=f"id=eq.{self.job_id}")
            self.error.emit(str(e))


# ── LinkedIn Workers ──────────────────────────────────────────────────────────

class LinkedInCookieWorker(QThread):
    progress = Signal(str)
    result_ready = Signal(dict)
    error = Signal(str)

    def __init__(self, job_id: str, post_url: str, cookies: dict | None,
                 lookback_days: int, max_comments: int | None, vpn: bool):
        super().__init__()
        self.job_id = job_id
        self.post_url = post_url
        self.cookies = cookies
        self.lookback_days = lookback_days
        self.max_comments = max_comments
        self.vpn = vpn
        self.db = SupabaseClient()

    def run(self):
        import requests

        if not self.cookies:
            self.error.emit("No LinkedIn cookies provided. Add a LinkedIn session in the Sessions tab.")
            return

        # Parse li_at and JSESSIONID from cookies dict
        li_at = self.cookies.get("li_at", "")
        jession = self.cookies.get("JSESSIONID", "").strip('"')

        if not li_at:
            self.error.emit("Missing li_at cookie. LinkedIn session may be invalid.")
            return

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "X-Li-Lang": "en_US",
            "X-Restli-Protocol-Version": "2.0.0",
            "LinkedIn-Version": "202401",
        }

        jar = requests.cookies.RequestsCookieJar()
        jar.set("li_at", li_at)
        if jession:
            jar.set("JSESSIONID", jession, domain=".linkedin.com")

        session = requests.Session()
        session.cookies = jar
        session.headers.update(headers)

        # Extract post URN from URL
        urn = self._extract_urn(self.post_url)
        if not urn:
            self.error.emit(f"Could not parse LinkedIn post URL: {self.post_url}")
            return

        self.progress.emit("Fetching post data...")
        post_data = self._fetch_post(session, urn)
        if not post_data:
            # Fallback to Playwright
            self.progress.emit("Cookie API failed — falling back to Playwright...")
            self.error.emit("Cookie API could not fetch this post. Use Playwright mode.")
            return

        self.progress.emit(f"Post fetched: {post_data.get('text', '')[:50]}...")

        # Store post record
        post_record = self.db.insert("instagram_posts", {
            "job_id": self.job_id,
            "shortcode": urn,
            "post_url": self.post_url,
            "post_text": post_data.get("text", ""),
            "posted_at": post_data.get("posted_at"),
            "likes": post_data.get("likes", 0),
            "comments_count": post_data.get("comments_count", 0),
            "platform": "linkedin",
        })

        comments_found = 0
        replies_found = 0

        # Fetch comments
        comments = self._fetch_comments(session, urn)
        self.progress.emit(f"Fetching comments... found {len(comments)}")

        for c in comments:
            if self.max_comments and comments_found >= self.max_comments:
                break
            self.db.insert("instagram_post_comments", {
                "job_id": self.job_id,
                "post_id": post_record["id"],
                "commenter_username": c.get("username", ""),
                "commenter_profile_url": c.get("profile_url", ""),
                "commenter_follower_count": c.get("follower_count"),
                "comment_text": c.get("text", ""),
                "comment_likes": c.get("likes", 0),
                "is_reply": c.get("is_reply", False),
                "parent_username": c.get("parent_username"),
                "parent_comment_id": c.get("parent_id"),
                "commented_at": c.get("commented_at"),
                "platform": "linkedin",
            })
            if c.get("is_reply"):
                replies_found += 1
            else:
                comments_found += 1

        self.result_ready.emit({
            "job_id": self.job_id,
            "comments_found": comments_found,
            "replies_found": replies_found,
        })

    def _extract_urn(self, url: str) -> str | None:
        # Handles:
        # https://www.linkedin.com/feed/update/urn:li:activity:...
        # https://www.linkedin.com/posts/actor-urn
        # https://www.linkedin.com/company/12345
        import urllib.parse
        import re

        # Try to find urn:li:activity:... pattern
        m = re.search(r"(urn:li:\w+:[^\s?]+)", url)
        if m:
            return urllib.parse.quote(m.group(1))

        # Try company/people URL
        m = re.search(r"linkedin\.com/(company|people)/(\w+)", url)
        if m:
            return f"urn:li:{m.group(1)}:{m.group(2)}"

        return None

    def _fetch_post(self, session, urn: str) -> dict | None:
        try:
            # Try social metadata endpoint
            url = f"https://www.linkedin.com/voyager/api/feed/socialMetadata?urns={urn}"
            resp = session.get(url, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                items = data.get("elements", [])
                if items:
                    item = items[0]
                    return {
                        "text": item.get("summary", ""),
                        "likes": item.get("totalLikes", 0),
                        "comments_count": item.get("totalComments", 0),
                        "posted_at": None,
                    }
            return None
        except Exception:
            return None

    def _fetch_comments(self, session, urn: str) -> list[dict]:
        import urllib.parse
        comments = []
        try:
            # Try the comments API
            encoded_urn = urllib.parse.quote(urn)
            url = (f"https://www.linkedin.com/voyager/api/feed/comments"
                   f"?q=comments&sortOrder=RELEVANCE&urn={encoded_urn}")
            resp = session.get(url, timeout=15)
            if resp.status_code != 200:
                return comments
            data = resp.json()
            elements = data.get("elements", [])
            for el in elements:
                actor = el.get("actor", {})
                comments.append({
                    "username": actor.get("miniProfile", {}).get("displayName", ""),
                    "profile_url": f"https://www.linkedin.com/in/{actor.get('miniProfile', {}).get('publicIdentifier', '')}",
                    "text": el.get("message", {}).get("text", ""),
                    "likes": el.get("likesSummary", {}).get("totalLikes", 0),
                    "is_reply": bool(el.get("parentComment")),
                    "parent_username": None,
                    "parent_id": el.get("parentComment", {}).get("commentUrn", ""),
                    "commented_at": el.get("created", {}).get("time", 0) // 1000 if el.get("created") else None,
                })
        except Exception:
            pass
        return comments


class LinkedInPlaywrightWorker(QThread):
    progress = Signal(str)
    result_ready = Signal(dict)
    error = Signal(str)

    def __init__(self, job_id: str, post_url: str, cookies: dict | None,
                 lookback_days: int, max_comments: int | None, vpn: bool):
        super().__init__()
        self.job_id = job_id
        self.post_url = post_url
        self.cookies = cookies
        self.lookback_days = lookback_days
        self.max_comments = max_comments
        self.vpn = vpn
        self.db = SupabaseClient()

    def run(self):
        import time

        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.error.emit("Playwright not installed. Run: pip install playwright && playwright install chromium")
            return

        self.progress.emit("Launching browser...")
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context()

                # Inject cookies if provided
                if self.cookies:
                    li_at = self.cookies.get("li_at", "")
                    jession = self.cookies.get("JSESSIONID", "").strip('"')
                    if li_at:
                        context.add_cookies([{
                            "name": "li_at",
                            "value": li_at,
                            "domain": ".linkedin.com",
                            "path": "/",
                        }])
                        if jession:
                            context.add_cookies([{
                                "name": "JSESSIONID",
                                "value": jession,
                                "domain": ".linkedin.com",
                                "path": "/",
                            }])

                page = context.new_page()
                self.progress.emit(f"Navigating to {self.post_url}...")
                page.goto(self.post_url, wait_until="networkidle", timeout=30000)
                time.sleep(2)

                # Scroll to load comments
                page.evaluate("window.scrollBy(0, 500)")
                time.sleep(1)

                # Extract post text
                post_text = ""
                try:
                    post_text = page.locator(".feed-shared-update-v2").first.locator(".feed-shared-text").inner_text()
                except Exception:
                    try:
                        post_text = page.locator(".scaffold-finite-spark").first.inner_text()
                    except Exception:
                        pass

                # Extract reactions
                likes = 0
                try:
                    reaction_text = page.locator(".social-details-social-counts__reactions-count").first.inner_text()
                    likes = int(reaction_text.replace(",", "")) if reaction_text.isdigit() else 0
                except Exception:
                    pass

                # Extract comments
                comments_found = 0
                replies_found = 0

                # Try to expand comments section
                try:
                    see_more = page.locator("button:has-text('View')").first
                    see_more.click()
                    time.sleep(1)
                except Exception:
                    pass

                comment_items = page.locator(".comments-comment-item").all()
                for item in comment_items:
                    if self.max_comments and comments_found >= self.max_comments:
                        break
                    try:
                        author = item.locator(".comments-post-meta__name").inner_text()
                        text = item.locator(".comments-comment-item__main-content").inner_text()
                        is_reply = bool(item.locator(".comments-comment-item--reply").count())

                        self.db.insert("instagram_post_comments", {
                            "job_id": self.job_id,
                            "post_id": None,  # Will be set after post insert
                            "commenter_username": author,
                            "commenter_profile_url": "",
                            "commenter_follower_count": None,
                            "comment_text": text,
                            "comment_likes": 0,
                            "is_reply": is_reply,
                            "parent_username": None,
                            "parent_comment_id": None,
                            "commented_at": None,
                            "platform": "linkedin",
                        })
                        if is_reply:
                            replies_found += 1
                        else:
                            comments_found += 1
                    except Exception:
                        pass

                browser.close()

            # Store post record (with placeholder post_id for comments)
            shortcode = self.post_url.split("/")[-1].split("?")[0]
            post_record = self.db.insert("instagram_posts", {
                "job_id": self.job_id,
                "shortcode": shortcode,
                "post_url": self.post_url,
                "post_text": post_text,
                "posted_at": None,
                "likes": likes,
                "comments_count": comments_found,
                "platform": "linkedin",
            })

            self.result_ready.emit({
                "job_id": self.job_id,
                "comments_found": comments_found,
                "replies_found": replies_found,
            })

        except Exception as e:
            self.error.emit(f"Playwright scrape failed: {e}")


# ── Main Window ───────────────────────────────────────────────────────────────

class ScrapeThreadCommenter:
    """Lightweight dict for display."""
    def __init__(self, d: dict):
        self.id = d.get("id", "")
        self.username = d.get("commenter_username", "")
        self.profile_url = d.get("commenter_profile_url", "")
        self.text = d.get("comment_text", "")
        self.likes = d.get("comment_likes", 0)
        self.is_reply = d.get("is_reply", False)
        self.parent_username = d.get("parent_username")
        self.commented_at = d.get("commented_at")
        self.is_enriched = d.get("is_enriched", False)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SP33D")
        self.resize(1100, 750)

        self.db = SupabaseClient()
        self._active_worker: Optional[ScrapeWorker] = None
        self._current_job_id: Optional[str] = None
        self._results_cache: list[ScrapeThreadCommenter] = []

        # ── Splash intro ─────────────────────────────────────────────────────────
        def _fade_opacity(obj, start: float, end: float, duration: int):
            eff = QGraphicsOpacityEffect(obj)
            obj.setGraphicsEffect(eff)
            eff.setOpacity(start)
            anim = QPropertyAnimation(eff, b"opacity")
            anim.setDuration(duration)
            anim.setStartValue(start)
            anim.setEndValue(end)
            anim.setEasingCurve(QEasingCurve.InOutQuad)
            anim.start()
            return anim

        overlay = QWidget(self)
        overlay.setFixedSize(self.size())
        overlay.setStyleSheet("background: #0F0F14;")

        sp33d_lbl = QLabel("SP33D", overlay)
        sp33d_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sp33d_lbl.setStyleSheet("""
            color: #8B5CF6;
            font-size: 72px;
            font-weight: 900;
            letter-spacing: 8px;
        """)
        sp33d_lbl.resize(self.size())
        sp33d_lbl.move(0, self.height() // 2 - 80)

        tagline_lbl = QLabel("Outbound marketing machine", overlay)
        tagline_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tagline_lbl.setStyleSheet("""
            color: #A78BFA;
            font-size: 18px;
            font-weight: 300;
            letter-spacing: 4px;
        """)
        tagline_lbl.resize(self.size())
        tagline_lbl.move(0, self.height() // 2 + 20)

        # Phase 1: SP33D fades in (800ms)
        _fade_opacity(sp33d_lbl, 0.0, 1.0, 800)
        # Phase 2: tagline fades in after 1.2s (600ms)
        QTimer.singleShot(1200, lambda: _fade_opacity(tagline_lbl, 0.0, 1.0, 600))
        # Phase 3: SP33D fades out after 2s total
        QTimer.singleShot(2000, lambda: _fade_opacity(sp33d_lbl, 1.0, 0.0, 500))
        # Phase 4: tagline fades out at 4s, then remove overlay
        def _cleanup():
            a = _fade_opacity(tagline_lbl, 1.0, 0.0, 500)
            a.finished.connect(overlay.deleteLater)
        QTimer.singleShot(4000, _cleanup)

        overlay.show()
        overlay.raise_()

        # ── New design system UI ──────────────────────────────────────────────────
        self._build_new_ui()

        log.info("[START] App launched, loading sessions and jobs")
        print("[VQUIL APP] Starting up...", flush=True)
        # Defer DB calls so the event loop has started (w.show() runs after __init__)
        QTimer.singleShot(0, self._ensure_platform_columns)
        QTimer.singleShot(100, self._refresh_home_kpis)
        QTimer.singleShot(100, self._refresh_sessions)
        QTimer.singleShot(100, self._refresh_jobs)
        QTimer.singleShot(100, self._refresh_icp_config)

    def _ensure_platform_columns(self):
        """Ensure platform column exists on all scrape tables."""
        # First ensure instagram_sessions is set up (it may be named instagram_sessions or scrape_sessions)
        # Try to add platform to instagram_sessions
        result = self.db.ddl(
            "ALTER TABLE instagram_sessions ADD COLUMN IF NOT EXISTS platform TEXT DEFAULT 'instagram';"
        )
        if not result.get("ok"):
            err = result.get("error", "")
            # 42P07 = relation already exists — column already there, OK
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not add platform to instagram_sessions: %s", err)
        else:
            log.info("[SCHEMA] Platform column ready on instagram_sessions")

        tables = ["instagram_scrape_jobs", "instagram_posts", "instagram_post_comments"]
        for tbl in tables:
            r = self.db.ddl(
                f"ALTER TABLE {tbl} ADD COLUMN IF NOT EXISTS platform TEXT DEFAULT 'instagram';"
            )
            if not r.get("ok"):
                err = r.get("error", "")
                if "42P07" not in err and "already exists" not in err.lower():
                    log.warning("[SCHEMA] Could not add platform to %s: %s", tbl, err)
            else:
                log.info("[SCHEMA] Platform column ready on %s", tbl)

        # Create enrichment_jobs table if not exists
        ej_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS enrichment_jobs (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                comment_id UUID,
                platform TEXT CHECK (platform IN ('instagram', 'linkedin')),
                status TEXT DEFAULT 'pending',
                collected_text JSONB DEFAULT '{}',
                filter_result JSONB DEFAULT '{}',
                contacts JSONB DEFAULT '[]',
                nodes_found INTEGER DEFAULT 0,
                text_length INTEGER DEFAULT 0,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        if not ej_result.get("ok"):
            err = ej_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create enrichment_jobs: %s", err)

        # Create quantrix_icp_configs table if not exists
        icp_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS quantrix_icp_configs (
                id SERIAL PRIMARY KEY,
                industries TEXT DEFAULT '',
                exclude_industries TEXT DEFAULT '',
                company_size_min INTEGER DEFAULT 0,
                company_size_max INTEGER DEFAULT 0,
                funding_stages TEXT DEFAULT '',
                countries TEXT DEFAULT '',
                exclude_countries TEXT DEFAULT '',
                include_title_keywords TEXT DEFAULT '',
                exclude_title_keywords TEXT DEFAULT '',
                exclude_companies TEXT DEFAULT '',
                icp_raw_text TEXT DEFAULT '',
                updated_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        if not icp_result.get("ok"):
            err = icp_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create quantrix_icp_configs: %s", err)

        # Create quantrix_prospects table if not exists
        prospects_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS quantrix_prospects (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                contact_name TEXT DEFAULT '',
                instagram_handle TEXT DEFAULT '',
                instagram_profile_url TEXT DEFAULT '',
                linkedin_url TEXT DEFAULT '',
                email TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                icp_status TEXT DEFAULT 'rejected',
                icp_score REAL DEFAULT 0.0,
                icp_signals JSONB DEFAULT '[]',
                icp_blockers JSONB DEFAULT '[]',
                icp_reasoning TEXT DEFAULT '',
                raw_data JSONB DEFAULT '{}',
                enrichment_sources JSONB DEFAULT '[]',
                last_enriched_at TIMESTAMPTZ DEFAULT NOW(),
                scrape_source TEXT DEFAULT '',
                enriched_at TIMESTAMPTZ DEFAULT NOW(),
                updated_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        if not prospects_result.get("ok"):
            err = prospects_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create quantrix_prospects: %s", err)

        # ── Reddit tables ──────────────────────────────────────────────────────
        reddit_jobs_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS reddit_scrape_jobs (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                scrape_type TEXT DEFAULT 'subreddit',
                target TEXT DEFAULT '',
                sort_order TEXT DEFAULT 'hot',
                time_filter TEXT DEFAULT 'day',
                max_posts INTEGER DEFAULT 100,
                status TEXT DEFAULT 'pending',
                posts_found INTEGER DEFAULT 0,
                comments_found INTEGER DEFAULT 0,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                completed_at TIMESTAMPTZ
            );
        """)
        if not reddit_jobs_result.get("ok"):
            err = reddit_jobs_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create reddit_scrape_jobs: %s", err)

        reddit_posts_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS reddit_posts (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                job_id UUID,
                subreddit TEXT DEFAULT '',
                author TEXT DEFAULT '',
                title TEXT DEFAULT '',
                selftext TEXT DEFAULT '',
                score INTEGER DEFAULT 0,
                num_comments INTEGER DEFAULT 0,
                permalink TEXT DEFAULT '',
                url TEXT DEFAULT '',
                created_utc TIMESTAMPTZ,
                scraped_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        if not reddit_posts_result.get("ok"):
            err = reddit_posts_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create reddit_posts: %s", err)

        reddit_comments_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS reddit_comments (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                job_id UUID,
                post_id UUID,
                author TEXT DEFAULT '',
                body TEXT DEFAULT '',
                score INTEGER DEFAULT 0,
                permalink TEXT DEFAULT '',
                created_utc TIMESTAMPTZ,
                scraped_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        if not reddit_comments_result.get("ok"):
            err = reddit_comments_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create reddit_comments: %s", err)

        # ── Twitter tables ─────────────────────────────────────────────────────
        twitter_jobs_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS twitter_scrape_jobs (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                scrape_type TEXT DEFAULT 'search',
                target TEXT DEFAULT '',
                result_type TEXT DEFAULT 'Top',
                max_tweets INTEGER DEFAULT 100,
                status TEXT DEFAULT 'pending',
                tweets_found INTEGER DEFAULT 0,
                users_found INTEGER DEFAULT 0,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                completed_at TIMESTAMPTZ
            );
        """)
        if not twitter_jobs_result.get("ok"):
            err = twitter_jobs_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create twitter_scrape_jobs: %s", err)

        twitter_posts_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS twitter_posts (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                job_id UUID,
                tweet_id TEXT DEFAULT '',
                username TEXT DEFAULT '',
                user_display_name TEXT DEFAULT '',
                raw_content TEXT DEFAULT '',
                likes INTEGER DEFAULT 0,
                retweets INTEGER DEFAULT 0,
                replies INTEGER DEFAULT 0,
                views INTEGER DEFAULT 0,
                permalink TEXT DEFAULT '',
                created_at TIMESTAMPTZ,
                scraped_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        if not twitter_posts_result.get("ok"):
            err = twitter_posts_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create twitter_posts: %s", err)

        twitter_users_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS twitter_users (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                job_id UUID,
                twitter_id TEXT DEFAULT '',
                username TEXT DEFAULT '',
                display_name TEXT DEFAULT '',
                bio TEXT DEFAULT '',
                followers INTEGER DEFAULT 0,
                following INTEGER DEFAULT 0,
                tweets_count INTEGER DEFAULT 0,
                verified INTEGER DEFAULT 0,
                description TEXT DEFAULT '',
                scraped_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        if not twitter_users_result.get("ok"):
            err = twitter_users_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create twitter_users: %s", err)

        # ── Facebook tables ────────────────────────────────────────────────────
        facebook_jobs_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS facebook_scrape_jobs (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                scrape_type TEXT DEFAULT 'page',
                target TEXT DEFAULT '',
                max_posts INTEGER DEFAULT 50,
                scrape_comments INTEGER DEFAULT 0,
                status TEXT DEFAULT 'pending',
                posts_found INTEGER DEFAULT 0,
                comments_found INTEGER DEFAULT 0,
                created_at TIMESTAMPTZ DEFAULT NOW(),
                completed_at TIMESTAMPTZ
            );
        """)
        if not facebook_jobs_result.get("ok"):
            err = facebook_jobs_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create facebook_scrape_jobs: %s", err)

        facebook_posts_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS facebook_posts (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                job_id UUID,
                page_name TEXT DEFAULT '',
                post_text TEXT DEFAULT '',
                likes INTEGER DEFAULT 0,
                comments_count INTEGER DEFAULT 0,
                shares INTEGER DEFAULT 0,
                reactions INTEGER DEFAULT 0,
                permalink TEXT DEFAULT '',
                posted_at TIMESTAMPTZ,
                scraped_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        if not facebook_posts_result.get("ok"):
            err = facebook_posts_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create facebook_posts: %s", err)

        facebook_comments_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS facebook_comments (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                job_id UUID,
                post_id UUID,
                author TEXT DEFAULT '',
                body TEXT DEFAULT '',
                likes INTEGER DEFAULT 0,
                permalink TEXT DEFAULT '',
                posted_at TIMESTAMPTZ,
                scraped_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        if not facebook_comments_result.get("ok"):
            err = facebook_comments_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create facebook_comments: %s", err)

        # ── Scrape Groups tables ─────────────────────────────────────────────────
        groups_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS scrape_groups (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                platform TEXT NOT NULL,
                group_type TEXT NOT NULL,
                name TEXT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        if not groups_result.get("ok"):
            err = groups_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create scrape_groups: %s", err)

        group_items_result = self.db.ddl("""
            CREATE TABLE IF NOT EXISTS scrape_group_items (
                id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                group_id UUID REFERENCES scrape_groups(id) ON DELETE CASCADE,
                item_value TEXT NOT NULL,
                item_type TEXT DEFAULT 'post_url',
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
        """)
        if not group_items_result.get("ok"):
            err = group_items_result.get("error", "")
            if "42P07" not in err and "already exists" not in err.lower():
                log.warning("[SCHEMA] Could not create scrape_group_items: %s", err)

    def _on_tab_changed(self, index: int):
        names = ["Scrape", "Sessions", "Results", "Watchlist", "ICP", "War Room"]
        if index < len(names):
            log.info("[USER] Tab switched to: %s", names[index])
        if index == 1:
            self._refresh_sessions()
        elif index == 0:
            self._refresh_jobs()
        elif index == 2:
            # Always switch to Comments sub-tab first
            self.results_tabs.setCurrentIndex(0)
            job_id = self._current_job_id if self._current_job_id else ""
            self._load_results(job_id)
        elif index == 3:
            self._refresh_watchlist()
        elif index == 4:
            self._refresh_icp_config()
        # index 5 = War Room — no action needed, QWebEngineView handles itself

    # ── Groups Widget ───────────────────────────────────────────────────────────

    def _build_groups_widget(self, platform: str, group_type: str) -> QWidget:
        """
        Reusable group manager widget for both post groups and ID groups.
        platform: 'instagram' | 'linkedin' | 'reddit' | 'twitter' | 'facebook'
        group_type: 'post' | 'id'
        """
        w = QWidget()
        main_lay = QHBoxLayout(w)
        main_lay.setContentsMargins(4, 4, 4, 4)
        main_lay.setSpacing(8)

        # ── Left panel: group list ───────────────────────────────────────────────
        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(0, 0, 0, 0)

        lbl = QLabel(f"{platform.title()} {group_type.title()} Groups")
        lbl.setStyleSheet("font-weight: bold; font-size: 13px;")
        left_lay.addWidget(lbl)

        group_list = QListWidget()
        group_list.setMinimumWidth(180)
        # Store parent widget ref so _on_group_selected can access detail panel directly
        group_list._groups_parent = None  # set after main_lay is built
        group_list.itemClicked.connect(
            lambda item, gl=group_list, p=platform, gt=group_type: self._on_group_selected(item, gl, p, gt)
        )
        left_lay.addWidget(group_list)

        btn_row = QHBoxLayout()
        add_btn = QPushButton("+ Add")
        add_btn.setFixedHeight(28)
        add_btn.clicked.connect(
            lambda _, gl=group_list, p=platform, gt=group_type: self._add_group(gl, p, gt)
        )
        del_btn = QPushButton("Delete")
        del_btn.setFixedHeight(28)
        del_btn.clicked.connect(
            lambda _, gl=group_list, p=platform, gt=group_type: self._delete_group(group_list, p, gt)
        )
        btn_row.addWidget(add_btn)
        btn_row.addWidget(del_btn)
        left_lay.addLayout(btn_row)

        # Store references on the widget for access by scrape methods
        w._platform = platform
        w._group_type = group_type
        w._group_list = group_list
        w._detail_widget = None  # set below

        # ── Right panel: group detail ────────────────────────────────────────────
        right = QWidget()
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(0, 0, 0, 0)

        detail_lbl = QLabel("Select a group from the left to view its items")
        detail_lbl.setStyleSheet("color: #888; font-size: 12px; padding: 8px;")
        right_lay.addWidget(detail_lbl)

        main_lay.addWidget(left, 1)
        main_lay.addWidget(right, 3)

        # Back-link from list to parent widget for _on_group_selected
        group_list._groups_parent = w
        w._detail_placeholder = detail_lbl
        w._detail_container = right
        w._detail_layout = right_lay

        return w

    def _on_group_selected(self, item: QListWidgetItem, group_list: QListWidget,
                            platform: str, group_type: str):
        """Load group items when a group is selected."""
        # Find the group id from the item's data
        group_id = item.data(100)
        group_name = item.text()

        # Get detail panel via direct parent reference
        gp = group_list._groups_parent
        detail_placeholder = gp._detail_placeholder
        detail_container = gp._detail_container

        # Remove placeholder
        detail_placeholder.setVisible(False)

        # Clear existing detail widgets
        for i in range(detail_container.layout().count()):
            child = detail_container.layout().itemAt(i).widget()
            if child and child != detail_placeholder:
                child.setVisible(False)
                detail_container.layout().removeWidget(child)
                child.deleteLater()

        # Build detail widget
        detail_w = QWidget()
        dl = QVBoxLayout(detail_w)
        dl.setContentsMargins(0, 0, 0, 0)

        # Group name header
        name_row = QHBoxLayout()
        name_lbl = QLabel(group_name)
        name_lbl.setStyleSheet("font-weight: bold; font-size: 14px;")
        name_row.addWidget(name_lbl)
        name_row.addStretch()
        dl.addLayout(name_row)

        # Items list
        items_list = QListWidget()
        items_list.setMinimumHeight(160)
        dl.addWidget(items_list)

        # Load items from DB
        items = self.db.select("scrape_group_items", eq=f"group_id=eq.{group_id}")
        for itm in items:
            items_list.addItem(itm.get("item_value", ""))

        # Add item row
        add_row = QHBoxLayout()
        item_input = QLineEdit()
        item_input.setPlaceholderText(
            "https://www.instagram.com/p/ABC123/" if group_type == "post"
            else "username or profile URL"
        )
        add_item_btn = QPushButton("Add")
        add_item_btn.setFixedHeight(28)

        def _do_add_item():
            val = item_input.text().strip()
            if not val:
                return
            self.db.insert("scrape_group_items", {
                "group_id": group_id,
                "item_value": val,
                "item_type": group_type,
            })
            items_list.addItem(val)
            item_input.clear()

        add_item_btn.clicked.connect(_do_add_item)
        item_input.returnPressed.connect(_do_add_item)

        del_item_btn = QPushButton("Remove Selected")
        del_item_btn.setFixedHeight(28)

        def _do_del_item():
            row = items_list.currentRow()
            if row < 0:
                return
            items = self.db.select("scrape_group_items", eq=f"group_id=eq.{group_id}")
            if row < len(items):
                self.db.delete("scrape_group_items", f"id=eq.{items[row]['id']}")
            items_list.takeItem(row)

        del_item_btn.clicked.connect(_do_del_item)

        add_row.addWidget(item_input, 1)
        add_row.addWidget(add_item_btn)
        add_row.addWidget(del_item_btn)
        dl.addLayout(add_row)

        # Scrape button
        scrape_btn = QPushButton(f"  SCRAPE {group_name.upper()}  ({items_list.count()} items)")
        scrape_btn.setStyleSheet("""
            QPushButton {
                background-color: #10B981;
                color: #fff;
                border: none;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: bold;
                border-radius: 4px;
            }
            QPushButton:hover { background-color: #059669; }
            QPushButton:pressed { background-color: #047857; }
        """)
        dl.addWidget(scrape_btn)

        # Wire scrape to platform+type
        scrape_btn.clicked.connect(
            lambda _, gid=group_id, p=platform, gt=group_type:
                self._scrape_group(gid, p, gt, scrape_btn)
        )

        dl.addStretch()
        detail_container.layout().addWidget(detail_w)

    def _add_group(self, group_list: QListWidget, platform: str, group_type: str):
        """Prompt for a group name and create it."""
        name, ok = QInputDialog.getText(self, "New Group", "Group name:")
        if not ok or not name.strip():
            return
        name = name.strip()
        row = group_list.findItems(name, Qt.MatchExactly)
        if row:
            QMessageBox.warning(self, "Duplicate", f"Group '{name}' already exists.")
            return
        result = self.db.insert("scrape_groups", {
            "platform": platform,
            "group_type": group_type,
            "name": name,
        })
        group_id = result.get("id")
        item = QListWidgetItem(name)
        item.setData(100, group_id)
        group_list.addItem(item)
        group_list.setCurrentItem(item)

    def _delete_group(self, group_list: QListWidget, platform: str, group_type: str):
        """Delete the currently selected group."""
        item = group_list.currentItem()
        if not item:
            return
        group_id = item.data(100)
        reply = QMessageBox.question(
            self, "Delete Group",
            f"Delete group '{item.text()}' and all its items?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        self.db.delete("scrape_groups", f"id=eq.{group_id}")
        row = group_list.row(item)
        group_list.takeItem(row)

    def _scrape_group(self, group_id: str, platform: str, group_type: str,
                      scrape_btn: QPushButton):
        """Load all items from a group and scrape each one using existing config."""
        items = self.db.select("scrape_group_items", eq=f"group_id=eq.{group_id}")
        if not items:
            QMessageBox.information(self, "Empty Group", "This group has no items to scrape.")
            return

        item_values = [itm["item_value"] for itm in items]
        total = len(item_values)
        log.info("[GROUP SCRAPE] platform=%s type=%s items=%d", platform, group_type, total)
        self.status_bar.showMessage(f"Starting group scrape: {total} items...")

        # Queue-based sequential scraping
        self._group_scrape_queue: list[tuple] = []
        self._group_scrape_index = 0
        self._group_scrape_total = total
        self._group_scrape_btn = scrape_btn

        # Build queue: (item_value, index, total)
        for i, val in enumerate(item_values):
            self._group_scrape_queue.append((val, i + 1, total))

        scrape_btn.setEnabled(False)
        scrape_btn.setText(f"Scraping 0/{total}...")
        self._scrape_next_in_group(platform, group_type)

    def _scrape_next_in_group(self, platform: str, group_type: str):
        """Pop the next item from the queue and scrape it."""
        if not self._group_scrape_queue:
            self._group_scrape_finished(platform, group_type)
            return

        item_value, idx, total = self._group_scrape_queue.pop(0)
        self.status_bar.showMessage(f"Scraping item {idx}/{total}: {item_value[:60]}")
        if self._group_scrape_btn:
            self._group_scrape_btn.setText(f"Scraping {idx}/{total}...")

        # Dispatch to the right scrape method based on platform + group_type
        try:
            if platform == "instagram":
                if group_type == "post":
                    self._scrape_ig_post_item(item_value)
                else:
                    self._scrape_ig_id_item(item_value)
            elif platform == "linkedin":
                if group_type == "post":
                    self._scrape_li_post_item(item_value)
                else:
                    self._scrape_li_id_item(item_value)
            elif platform == "reddit":
                self._scrape_rd_post_item(item_value)
            elif platform == "twitter":
                self._scrape_tw_id_item(item_value)
            elif platform == "facebook":
                self._scrape_fb_id_item(item_value)
        except Exception as e:
            log.error("[GROUP SCRAPE] dispatch error: %s", e)
            self._scrape_next_in_group(platform, group_type)

    def _scrape_ig_post_item(self, url: str):
        """Scrape a single Instagram post URL as part of a group."""
        tech = "graphql" if self.tech_group.id(self.tech_group.checkedButton()) == 0 else "browser"
        lookback = self.lookback.value()
        max_comments = self.max_comments.value() if self.max_comments_cb.isChecked() else None
        vpn = self.vpn_cb.isChecked()
        session_name = self.session_combo.currentText()
        cookies = None
        if tech == "graphql" and session_name:
            session = self.db.select_one("instagram_sessions", f"name=eq.{session_name}")
            if session:
                cookies = session.get("cookie_json")

        job = self.db.insert("instagram_scrape_jobs", {
            "scrape_technology": tech, "post_url": url,
            "comment_lookback_days": lookback, "max_comments": max_comments,
            "vpn_enabled": vpn, "session_name": session_name or None,
            "status": "pending", "platform": "instagram",
        })
        worker = ScrapeWorker(job["id"], tech, url, lookback, max_comments, vpn, cookies)
        worker.error.connect(lambda m: self._on_group_item_error("instagram", "post", m))
        worker.finished.connect(lambda: self._on_group_item_done("instagram", "post"))
        worker.start()

    def _scrape_ig_id_item(self, username: str):
        """Scrape a single Instagram ID/monitor as part of a group."""
        username = username.lstrip('@').split('/')[-1].rstrip('/')
        tech = "graphql" if self.monitor_tech_group.id(self.monitor_tech_group.checkedButton()) == 0 else "browser"
        post_days = self.monitor_post_days.value()
        max_posts = self.monitor_max_posts.value()
        comment_days = self.monitor_comment_days.value()
        vpn = self.monitor_vpn_cb.isChecked()
        session_name = self.monitor_session_combo.currentText()
        cookies = None
        if tech == "graphql" and session_name:
            session = self.db.select_one("instagram_sessions", f"name=eq.{session_name}")
            if session:
                cookies = session.get("cookie_json")

        job = self.db.insert("instagram_scrape_jobs", {
            "scrape_technology": tech, "post_url": f"@{username}",
            "comment_lookback_days": comment_days, "max_comments": None,
            "vpn_enabled": vpn, "session_name": session_name or None,
            "status": "pending", "platform": "instagram",
            "job_type": "monitor", "monitored_username": username,
            "max_posts": max_posts,
        })
        worker = MonitorWorker(job["id"], username, tech, post_days, max_posts, comment_days, vpn, cookies)
        worker.error.connect(lambda m: self._on_group_item_error("instagram", "id", m))
        worker.finished.connect(lambda: self._on_group_item_done("instagram", "id"))
        worker.start()

    def _scrape_li_post_item(self, url: str):
        """Scrape a single LinkedIn post URL as part of a group."""
        tech_id = self.li_tech_group.id(self.li_tech_group.checkedButton())
        tech = "cookie" if tech_id == 0 else "playwright"
        lookback = self.li_lookback.value()
        max_comments = self.li_max_comments.value() if self.li_max_comments_cb.isChecked() else None
        vpn = self.li_vpn_cb.isChecked()
        session_name = self.li_session_combo.currentText()
        cookies = None
        if session_name:
            session = self.db.select_one("instagram_sessions", f"name=eq.{session_name}")
            if session:
                cookies = session.get("cookie_json")

        job = self.db.insert("instagram_scrape_jobs", {
            "scrape_technology": tech, "post_url": url,
            "comment_lookback_days": lookback, "max_comments": max_comments,
            "vpn_enabled": vpn, "session_name": session_name or None,
            "status": "pending", "platform": "linkedin",
        })
        if tech == "cookie":
            worker = LinkedInCookieWorker(job["id"], url, cookies, lookback, max_comments, vpn)
        else:
            worker = LinkedInPlaywrightWorker(job["id"], url, cookies, lookback, max_comments, vpn)
        worker.error.connect(lambda m: self._on_group_item_error("linkedin", "post", m))
        worker.finished.connect(lambda: self._on_group_item_done("linkedin", "post"))
        worker.start()

    def _scrape_li_id_item(self, url: str):
        """Scrape a single LinkedIn profile/company ID as part of a group."""
        tech_id = self.li_monitor_tech_group.id(self.li_monitor_tech_group.checkedButton())
        tech = "cookie" if tech_id == 0 else "playwright"
        post_days = self.li_monitor_days.value()
        max_posts = self.li_monitor_max_posts.value()
        comment_days = self.li_monitor_comment_days.value()
        vpn = self.li_monitor_vpn_cb.isChecked()
        session_name = self.li_monitor_session_combo.currentText()
        cookies = None
        if session_name:
            session = self.db.select_one("instagram_sessions", f"name=eq.{session_name}")
            if session:
                cookies = session.get("cookie_json")

        job = self.db.insert("instagram_scrape_jobs", {
            "scrape_technology": tech, "post_url": url,
            "comment_lookback_days": comment_days, "max_comments": None,
            "vpn_enabled": vpn, "session_name": session_name or None,
            "status": "pending", "platform": "linkedin",
            "job_type": "monitor", "max_posts": max_posts,
        })
        if tech == "cookie":
            worker = LinkedInCookieWorker(job["id"], url, cookies, 0, None, vpn)
        else:
            worker = LinkedInPlaywrightWorker(job["id"], url, cookies, 0, None, vpn)
        worker.error.connect(lambda m: self._on_group_item_error("linkedin", "id", m))
        worker.finished.connect(lambda: self._on_group_item_done("linkedin", "id"))
        worker.start()

    def _scrape_rd_post_item(self, url: str):
        """Scrape a single Reddit post URL as part of a group."""
        max_comments = self.rd_post_max_comments.value()
        depth = self.rd_post_depth.value()
        sort_id = self.rd_post_sort_group.id(self.rd_post_sort_group.checkedButton())
        sort = "Top" if sort_id == 0 else "New"

        job = self.db.insert("reddit_scrape_jobs", {
            "scrape_type": "post_url",
            "target": url,
            "max_posts": max_comments,
            "status": "pending",
        })

        from reddit_worker import RedditWorker
        worker = RedditWorker(
            job_id=job["id"],
            scrape_type="post_url",
            target=url,
            max_posts=max_comments,
            comment_depth=depth,
        )
        worker.error.connect(lambda m: self._on_group_item_error("reddit", "post", m))
        worker.finished.connect(lambda: self._on_group_item_done("reddit", "post"))
        worker.start()

    def _scrape_tw_id_item(self, handle: str):
        """Scrape a single Twitter user as part of a group."""
        handle = handle.lstrip('@').split('/')[-1].rstrip('/')
        max_tweets = self.tw_user_max.value()

        job = self.db.insert("twitter_scrape_jobs", {
            "scrape_type": "user",
            "target": handle,
            "max_tweets": max_tweets,
            "status": "pending",
        })

        from twitter_worker import TwitterWorker
        worker = TwitterWorker(
            job_id=job["id"],
            scrape_type="user",
            target=handle,
            max_tweets=max_tweets,
        )
        worker.error.connect(lambda m: self._on_group_item_error("twitter", "id", m))
        worker.finished.connect(lambda: self._on_group_item_done("twitter", "id"))
        worker.start()

    def _scrape_fb_id_item(self, identifier: str):
        """Scrape a single Facebook page/group as part of a group."""
        max_posts = self.fb_page_max.value()
        scrape_comments = self.fb_page_comments_cb.isChecked()

        job = self.db.insert("facebook_scrape_jobs", {
            "scrape_type": "page",
            "target": identifier,
            "max_posts": max_posts,
            "scrape_comments": int(scrape_comments),
            "status": "pending",
        })

        from facebook_worker import FacebookWorker
        worker = FacebookWorker(
            job_id=job["id"],
            scrape_type="page",
            target=identifier,
            max_posts=max_posts,
            scrape_comments=scrape_comments,
        )
        worker.error.connect(lambda m: self._on_group_item_error("facebook", "id", m))
        worker.finished.connect(lambda: self._on_group_item_done("facebook", "id"))
        worker.start()

    def _on_group_item_done(self, platform: str, group_type: str):
        """Called after each item in a group scrape finishes."""
        self._scrape_next_in_group(platform, group_type)

    def _on_group_item_error(self, platform: str, group_type: str, msg: str):
        """Called on error; log and continue to next item."""
        log.error("[GROUP SCRAPE ERROR] %s", msg)
        self._scrape_next_in_group(platform, group_type)

    def _scrape_group_finished(self, platform: str, group_type: str):
        """Called when all items in a group are done."""
        total = self._group_scrape_total
        if self._group_scrape_btn:
            self._group_scrape_btn.setEnabled(True)
            self._group_scrape_btn.setText(f"SCRAPE COMPLETE — {total} items")
        self.status_bar.showMessage(f"Group scrape complete: {total} items processed")
        self._refresh_jobs()

    # ── Scrape Tab ─────────────────────────────────────────────────────────────

    def _build_scrape_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        # Platform selector
        plat_lay = QHBoxLayout()
        plat_lay.addWidget(QLabel("Platform:"))
        self.scrape_platform_group = QButtonGroup()
        r_ig = QRadioButton("Instagram")
        r_li = QRadioButton("LinkedIn")
        r_rd = QRadioButton("Reddit")
        r_tw = QRadioButton("Twitter")
        r_fb = QRadioButton("Facebook")
        r_ig.setChecked(True)
        self.scrape_platform_group.addButton(r_ig, 0)
        self.scrape_platform_group.addButton(r_li, 1)
        self.scrape_platform_group.addButton(r_rd, 2)
        self.scrape_platform_group.addButton(r_tw, 3)
        self.scrape_platform_group.addButton(r_fb, 4)
        self.scrape_platform_group.idClicked.connect(self._on_scrape_platform_changed)
        plat_lay.addWidget(r_ig)
        plat_lay.addWidget(r_li)
        plat_lay.addWidget(r_rd)
        plat_lay.addWidget(r_tw)
        plat_lay.addWidget(r_fb)
        plat_lay.addStretch()
        l.addLayout(plat_lay)

        self.scrape_platform = "instagram"

        # ── IG Scrape Sub-Tabs ───────────────────────────────────────────────
        self.ig_scrape_sub_tabs = QTabWidget()

        # Post sub-tab (existing functionality)
        post_widget = QWidget()
        post_lay = QVBoxLayout(post_widget)

        form = QGroupBox("Scrape Configuration")
        fl = QFormLayout()

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://www.instagram.com/p/ABC123/")
        fl.addRow("Post URL:", self.url_input)

        self.tech_group = QButtonGroup()
        r_graphql = QRadioButton("GraphQL (fast, needs cookies)")
        r_browser = QRadioButton("Browser Agent (slower, more robust)")
        r_graphql.setChecked(True)
        self.tech_group.addButton(r_graphql, 0)
        self.tech_group.addButton(r_browser, 1)
        tech_lay = QHBoxLayout()
        tech_lay.addWidget(r_graphql)
        tech_lay.addWidget(r_browser)
        fl.addRow("Technology:", tech_lay)

        self.lookback = QSpinBox()
        self.lookback.setRange(1, 21)
        self.lookback.setValue(7)
        fl.addRow("Comment lookback (days):", self.lookback)

        self.max_comments_cb = QCheckBox("Set max comments cap")
        self.max_comments = QSpinBox()
        self.max_comments.setRange(1, 9999)
        self.max_comments.setValue(100)
        self.max_comments.setEnabled(False)
        self.max_comments_cb.toggled.connect(self.max_comments.setEnabled)
        h = QHBoxLayout()
        h.addWidget(self.max_comments_cb)
        h.addWidget(self.max_comments)
        fl.addRow("Max comments:", h)

        self.vpn_cb = QCheckBox("Use UrbanVPN proxy")
        fl.addRow("VPN:", self.vpn_cb)

        self.session_combo = QComboBox()
        self.session_combo.setMinimumWidth(200)
        fl.addRow("Session:", self.session_combo)

        form.setLayout(fl)
        post_lay.addWidget(form)

        btn_lay = QHBoxLayout()
        self.start_btn = QPushButton("START SCRAPE")
        self.start_btn.clicked.connect(self._do_scrape)
        btn_lay.addWidget(self.start_btn)
        post_lay.addLayout(btn_lay)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        post_lay.addWidget(self.progress_bar)

        self.ig_scrape_sub_tabs.addTab(post_widget, "Post")

        # ID Monitoring sub-tab
        self.ig_scrape_sub_tabs.addTab(self._build_monitor_tab(), "ID Monitoring")

        # ── IG Groups Sub-Tab ───────────────────────────────────────────────
        self.ig_scrape_sub_tabs.addTab(self._build_groups_widget("instagram", "post"), "Post Groups")
        self.ig_scrape_sub_tabs.addTab(self._build_groups_widget("instagram", "id"), "ID Groups")

        # ── LI Scrape Sub-Tabs ──────────────────────────────────────────────
        self.li_scrape_sub_tabs = QTabWidget()
        self.li_scrape_sub_tabs.addTab(self._build_li_post_tab(), "Post")
        self.li_scrape_sub_tabs.addTab(self._build_li_profile_tab(), "Profile")
        self.li_scrape_sub_tabs.addTab(self._build_li_monitor_tab(), "ID Monitoring")
        self.li_scrape_sub_tabs.addTab(self._build_groups_widget("linkedin", "post"), "Post Groups")
        self.li_scrape_sub_tabs.addTab(self._build_groups_widget("linkedin", "id"), "ID Groups")

        # Stack for IG vs LI content
        self.ig_scrape_container = QWidget()
        ig_c_lay = QVBoxLayout(self.ig_scrape_container)
        ig_c_lay.addWidget(self.ig_scrape_sub_tabs)

        self.li_scrape_container = QWidget()
        li_c_lay = QVBoxLayout(self.li_scrape_container)
        li_c_lay.addWidget(self.li_scrape_sub_tabs)
        self.li_scrape_container.setVisible(False)

        # Reddit container
        self.rd_scrape_sub_tabs = QTabWidget()
        self.rd_scrape_sub_tabs.addTab(self._build_reddit_subreddit_tab(), "Subreddit")
        self.rd_scrape_sub_tabs.addTab(self._build_reddit_user_tab(), "User")
        self.rd_scrape_sub_tabs.addTab(self._build_reddit_search_tab(), "Search")
        self.rd_scrape_sub_tabs.addTab(self._build_reddit_post_url_tab(), "Post URL")
        self.rd_scrape_sub_tabs.addTab(self._build_groups_widget("reddit", "post"), "Groups")
        self.rd_scrape_container = QWidget()
        rd_c_lay = QVBoxLayout(self.rd_scrape_container)
        rd_c_lay.addWidget(self.rd_scrape_sub_tabs)
        self.rd_scrape_container.setVisible(False)

        # Twitter container
        self.tw_scrape_sub_tabs = QTabWidget()
        self.tw_scrape_sub_tabs.addTab(self._build_twitter_search_tab(), "Search")
        self.tw_scrape_sub_tabs.addTab(self._build_twitter_user_tab(), "User")
        self.tw_scrape_sub_tabs.addTab(self._build_twitter_followers_tab(), "Followers")
        self.tw_scrape_sub_tabs.addTab(self._build_groups_widget("twitter", "id"), "Groups")
        self.tw_scrape_container = QWidget()
        tw_c_lay = QVBoxLayout(self.tw_scrape_container)
        tw_c_lay.addWidget(self.tw_scrape_sub_tabs)
        self.tw_scrape_container.setVisible(False)

        # Facebook container
        self.fb_scrape_sub_tabs = QTabWidget()
        self.fb_scrape_sub_tabs.addTab(self._build_facebook_page_tab(), "Page")
        self.fb_scrape_sub_tabs.addTab(self._build_facebook_group_tab(), "Group")
        self.fb_scrape_sub_tabs.addTab(self._build_groups_widget("facebook", "id"), "Groups")
        self.fb_scrape_container = QWidget()
        fb_c_lay = QVBoxLayout(self.fb_scrape_container)
        fb_c_lay.addWidget(self.fb_scrape_sub_tabs)
        self.fb_scrape_container.setVisible(False)

        self.scrape_content_stack = QStackedWidget()
        self.scrape_content_stack.addWidget(self.ig_scrape_container)
        self.scrape_content_stack.addWidget(self.li_scrape_container)
        self.scrape_content_stack.addWidget(self.rd_scrape_container)
        self.scrape_content_stack.addWidget(self.tw_scrape_container)
        self.scrape_content_stack.addWidget(self.fb_scrape_container)

        l.addWidget(self.scrape_content_stack)

        # Jobs table
        self.jobs_table = QTableWidget()
        self.jobs_table.setColumnCount(7)
        self.jobs_table.setHorizontalHeaderLabels(
            ["Job ID", "Technology", "Post URL", "Status", "Platform", "Comments", "Created"]
        )
        self.jobs_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.jobs_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.jobs_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.jobs_table.itemClicked.connect(self._on_job_row_clicked)
        l.addWidget(QLabel("Recent Jobs:"))
        l.addWidget(self.jobs_table)

        self.scrape_tab = w

    def _build_monitor_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("ID Monitoring Configuration")
        fl = QFormLayout()

        self.monitor_username = QLineEdit()
        self.monitor_username.setPlaceholderText("username or https://www.instagram.com/username/")
        fl.addRow("Instagram ID/Profile:", self.monitor_username)

        self.monitor_tech_group = QButtonGroup()
        r_graphql = QRadioButton("GraphQL (fast, needs cookies)")
        r_browser = QRadioButton("Browser Agent (slower, more robust)")
        r_graphql.setChecked(True)
        self.monitor_tech_group.addButton(r_graphql, 0)
        self.monitor_tech_group.addButton(r_browser, 1)
        tech_lay = QHBoxLayout()
        tech_lay.addWidget(r_graphql)
        tech_lay.addWidget(r_browser)
        fl.addRow("Technology:", tech_lay)

        # Post date range
        self.monitor_post_days = QSpinBox()
        self.monitor_post_days.setRange(1, 365)
        self.monitor_post_days.setValue(30)
        fl.addRow("Scrape posts from last (days):", self.monitor_post_days)

        self.monitor_max_posts = QSpinBox()
        self.monitor_max_posts.setRange(0, 1000)
        self.monitor_max_posts.setValue(0)
        fl.addRow("Max posts (0=unlimited):", self.monitor_max_posts)

        # Comment date range
        self.monitor_comment_days = QSpinBox()
        self.monitor_comment_days.setRange(1, 365)
        self.monitor_comment_days.setValue(30)
        fl.addRow("Scrape comments from last (days):", self.monitor_comment_days)

        self.monitor_vpn_cb = QCheckBox("Use UrbanVPN proxy")
        fl.addRow("VPN:", self.monitor_vpn_cb)

        self.monitor_session_combo = QComboBox()
        self.monitor_session_combo.setMinimumWidth(200)
        fl.addRow("Session:", self.monitor_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.monitor_start_btn = QPushButton("START MONITOR SCRAPE")
        self.monitor_start_btn.clicked.connect(self._do_monitor_scrape)
        btn_lay.addWidget(self.monitor_start_btn)
        l.addLayout(btn_lay)

        self.monitor_progress = QProgressBar()
        self.monitor_progress.setVisible(False)
        l.addWidget(self.monitor_progress)

        l.addStretch()
        return w

    def _do_scrape(self):
        url = self.url_input.text().strip()
        log.info("[USER] START SCRAPE clicked | url=%s", url)
        if not url or "instagram.com" not in url:
            log.info("[ACTION] Invalid URL rejected")
            QMessageBox.warning(self, "Invalid URL", "Enter a valid Instagram post URL.")
            return

        tech = "graphql" if self.tech_group.id(self.tech_group.checkedButton()) == 0 else "browser"
        lookback = self.lookback.value()
        max_comments = self.max_comments.value() if self.max_comments_cb.isChecked() else None
        vpn = self.vpn_cb.isChecked()
        session_name = self.session_combo.currentText()

        cookies = None
        if tech == "graphql" and session_name:
            session = self.db.select_one("instagram_sessions", f"name=eq.{session_name}")
            if session:
                cookies = session.get("cookie_json")

        # Create job
        log.info("[ACTION] Creating job | tech=%s lookback=%s max=%s vpn=%s session=%s",
                 tech, lookback, max_comments, vpn, session_name)

        job = self.db.insert("instagram_scrape_jobs", {
            "scrape_technology": tech,
            "post_url": url,
            "comment_lookback_days": lookback,
            "max_comments": max_comments,
            "vpn_enabled": vpn,
            "session_name": session_name or None,
            "status": "pending",
            "platform": "instagram",
        })

        log.info("[ACTION] Job created in DB | job_id=%s", job["id"])
        self.status_bar.showMessage(f"Job created: {job['id']}")
        self.start_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # indeterminate

        self._current_job_id = job["id"]
        self._active_worker = ScrapeWorker(
            job["id"], tech, url, lookback, max_comments, vpn, cookies
        )
        self._active_worker.progress.connect(self._on_scrape_progress)
        self._active_worker.result_ready.connect(self._on_scrape_done)
        self._active_worker.error.connect(self._on_scrape_error)
        self._active_worker.finished.connect(self._on_worker_finished)
        self._active_worker.start()

    def _on_scrape_progress(self, msg: str):
        self.status_bar.showMessage(msg)

    def _on_scrape_done(self, result: dict):
        log.info("[SCRAPE DONE] posts=%s comments=%s replies=%s",
                 result['posts_found'], result['comments_found'], result['replies_found'])
        self.status_bar.showMessage(
            f"Scrape complete — {result['comments_found']} comments, {result['replies_found']} replies"
        )
        self._refresh_jobs()
        self.tabs.setCurrentIndex(2)  # Switch to Results
        self._load_results(self._current_job_id)
        # Promote scraped profiles to unprocessed
        if self._current_job_id:
            self._promote_commenters_to_unprocessed(self._current_job_id, "instagram")

    def _on_scrape_error(self, msg: str):
        log.info("[SCRAPE ERROR] %s", msg)
        QMessageBox.critical(self, "Scrape Error", msg)
        self.status_bar.showMessage(f"Error: {msg}")

    def _on_worker_finished(self):
        self.start_btn.setEnabled(True)
        self.progress_bar.setVisible(False)

    def _do_monitor_scrape(self):
        raw = self.monitor_username.text().strip()
        # Extract username from URL or use raw input
        if "instagram.com" in raw:
            import re
            match = re.search(r'instagram\.com/([^/?]+)', raw)
            username = match.group(1).rstrip('/') if match else raw.lstrip('@')
        else:
            username = raw.lstrip('@')
        log.info("[USER] START MONITOR SCRAPE clicked | user=%s", username)
        if not username:
            QMessageBox.warning(self, "Invalid Username", "Enter an Instagram username.")
            return

        tech = "graphql" if self.monitor_tech_group.id(self.monitor_tech_group.checkedButton()) == 0 else "browser"
        post_days = self.monitor_post_days.value()
        max_posts = self.monitor_max_posts.value()
        comment_days = self.monitor_comment_days.value()
        vpn = self.monitor_vpn_cb.isChecked()
        session_name = self.monitor_session_combo.currentText()

        cookies = None
        if tech == "graphql" and session_name:
            session = self.db.select_one("instagram_sessions", f"name=eq.{session_name}")
            if session:
                cookies = session.get("cookie_json")

        # Create job
        job = self.db.insert("instagram_scrape_jobs", {
            "scrape_technology": tech,
            "post_url": f"@{username}",
            "comment_lookback_days": comment_days,
            "max_comments": None,
            "vpn_enabled": vpn,
            "session_name": session_name or None,
            "status": "pending",
            "platform": "instagram",
            "job_type": "monitor",
            "monitored_username": username,
            "max_posts": max_posts,
        })

        log.info("[ACTION] Monitor job created | job_id=%s user=%s", job["id"][:8], username)
        self.status_bar.showMessage(f"Monitor job created for @{username}")
        self.monitor_start_btn.setEnabled(False)
        self.monitor_progress.setVisible(True)
        self.monitor_progress.setRange(0, 0)

        self._current_job_id = job["id"]
        self._active_worker = MonitorWorker(
            job["id"], username, tech, post_days, max_posts, comment_days, vpn, cookies
        )
        self._active_worker.progress.connect(self._on_monitor_progress)
        self._active_worker.result_ready.connect(self._on_monitor_done)
        self._active_worker.error.connect(self._on_monitor_error)
        self._active_worker.finished.connect(self._on_monitor_finished)
        self._active_worker.start()

    def _on_monitor_progress(self, msg: str):
        self.status_bar.showMessage(msg)

    def _on_monitor_done(self, result: dict):
        log.info("[MONITOR DONE] posts=%s comments=%s replies=%s",
                 result['posts_found'], result['comments_found'], result['replies_found'])
        self.status_bar.showMessage(
            f"Monitor complete — {result['posts_found']} posts, {result['comments_found']} comments"
        )
        self._refresh_jobs()
        self.tabs.setCurrentIndex(3)  # Switch to Watchlist
        self._refresh_watchlist()

    def _on_monitor_error(self, msg: str):
        log.info("[MONITOR ERROR] %s", msg)
        QMessageBox.critical(self, "Monitor Error", msg)
        self.status_bar.showMessage(f"Error: {msg}")

    def _on_monitor_finished(self):
        self.monitor_start_btn.setEnabled(True)
        self.monitor_progress.setVisible(False)

    # ── LinkedIn Sub-Tab Builders ──────────────────────────────────────────────

    def _build_li_post_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("Scrape LinkedIn Post")
        fl = QFormLayout()

        self.li_url_input = QLineEdit()
        self.li_url_input.setPlaceholderText("https://www.linkedin.com/feed/update/...")
        fl.addRow("Post URL:", self.li_url_input)

        self.li_tech_group = QButtonGroup()
        r_cookie = QRadioButton("Cookie API (fast)")
        r_pw = QRadioButton("Playwright (robust)")
        r_cookie.setChecked(True)
        self.li_tech_group.addButton(r_cookie, 0)
        self.li_tech_group.addButton(r_pw, 1)
        tech_lay = QHBoxLayout()
        tech_lay.addWidget(r_cookie)
        tech_lay.addWidget(r_pw)
        fl.addRow("Technology:", tech_lay)

        self.li_lookback = QSpinBox()
        self.li_lookback.setRange(1, 365)
        self.li_lookback.setValue(30)
        fl.addRow("Comment lookback (days):", self.li_lookback)

        self.li_max_comments_cb = QCheckBox("Set max comments cap")
        self.li_max_comments = QSpinBox()
        self.li_max_comments.setRange(1, 9999)
        self.li_max_comments.setValue(100)
        self.li_max_comments.setEnabled(False)
        self.li_max_comments_cb.toggled.connect(self.li_max_comments.setEnabled)
        h = QHBoxLayout()
        h.addWidget(self.li_max_comments_cb)
        h.addWidget(self.li_max_comments)
        fl.addRow("Max comments:", h)

        self.li_vpn_cb = QCheckBox("Use UrbanVPN proxy")
        fl.addRow("VPN:", self.li_vpn_cb)

        self.li_session_combo = QComboBox()
        self.li_session_combo.setMinimumWidth(200)
        fl.addRow("Session:", self.li_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.li_start_btn = QPushButton("START SCRAPE")
        self.li_start_btn.clicked.connect(self._do_li_scrape)
        btn_lay.addWidget(self.li_start_btn)
        l.addLayout(btn_lay)

        self.li_post_progress = QProgressBar()
        self.li_post_progress.setVisible(False)
        l.addWidget(self.li_post_progress)

        l.addStretch()
        return w

    def _build_li_profile_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("Scrape LinkedIn Profile / Company")
        fl = QFormLayout()

        self.li_profile_url_input = QLineEdit()
        self.li_profile_url_input.setPlaceholderText("https://www.linkedin.com/in/username/ or /company/name/")
        fl.addRow("Profile/Company URL:", self.li_profile_url_input)

        self.li_profile_tech_group = QButtonGroup()
        r_cookie = QRadioButton("Cookie API (fast)")
        r_pw = QRadioButton("Playwright (robust)")
        r_cookie.setChecked(True)
        self.li_profile_tech_group.addButton(r_cookie, 0)
        self.li_profile_tech_group.addButton(r_pw, 1)
        tech_lay = QHBoxLayout()
        tech_lay.addWidget(r_cookie)
        tech_lay.addWidget(r_pw)
        fl.addRow("Technology:", tech_lay)

        self.li_profile_scope_group = QButtonGroup()
        r_basic = QRadioButton("Basic info")
        r_full = QRadioButton("Full profile")
        r_basic.setChecked(True)
        self.li_profile_scope_group.addButton(r_basic, 0)
        self.li_profile_scope_group.addButton(r_full, 1)
        sl = QHBoxLayout()
        sl.addWidget(r_basic)
        sl.addWidget(r_full)
        fl.addRow("Scope:", sl)

        self.li_profile_vpn_cb = QCheckBox("Use UrbanVPN proxy")
        fl.addRow("VPN:", self.li_profile_vpn_cb)

        self.li_profile_session_combo = QComboBox()
        self.li_profile_session_combo.setMinimumWidth(200)
        fl.addRow("Session:", self.li_profile_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.li_profile_start_btn = QPushButton("START SCRAPE")
        self.li_profile_start_btn.clicked.connect(self._do_li_profile_scrape)
        btn_lay.addWidget(self.li_profile_start_btn)
        l.addLayout(btn_lay)

        self.li_profile_progress = QProgressBar()
        self.li_profile_progress.setVisible(False)
        l.addWidget(self.li_profile_progress)

        l.addStretch()
        return w

    def _build_li_monitor_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("LinkedIn ID Monitoring")
        fl = QFormLayout()

        self.li_monitor_url_input = QLineEdit()
        self.li_monitor_url_input.setPlaceholderText("https://www.linkedin.com/company/name/ or /in/username/")
        fl.addRow("Company/Profile URL:", self.li_monitor_url_input)

        self.li_monitor_tech_group = QButtonGroup()
        r_cookie = QRadioButton("Cookie API (fast)")
        r_pw = QRadioButton("Playwright (robust)")
        r_cookie.setChecked(True)
        self.li_monitor_tech_group.addButton(r_cookie, 0)
        self.li_monitor_tech_group.addButton(r_pw, 1)
        tech_lay = QHBoxLayout()
        tech_lay.addWidget(r_cookie)
        tech_lay.addWidget(r_pw)
        fl.addRow("Technology:", tech_lay)

        self.li_monitor_days = QSpinBox()
        self.li_monitor_days.setRange(1, 365)
        self.li_monitor_days.setValue(30)
        fl.addRow("Scrape posts from last (days):", self.li_monitor_days)

        self.li_monitor_max_posts = QSpinBox()
        self.li_monitor_max_posts.setRange(0, 1000)
        self.li_monitor_max_posts.setValue(0)
        fl.addRow("Max posts (0=unlimited):", self.li_monitor_max_posts)

        self.li_monitor_comment_days = QSpinBox()
        self.li_monitor_comment_days.setRange(1, 365)
        self.li_monitor_comment_days.setValue(30)
        fl.addRow("Scrape comments from last (days):", self.li_monitor_comment_days)

        self.li_monitor_vpn_cb = QCheckBox("Use UrbanVPN proxy")
        fl.addRow("VPN:", self.li_monitor_vpn_cb)

        self.li_monitor_session_combo = QComboBox()
        self.li_monitor_session_combo.setMinimumWidth(200)
        fl.addRow("Session:", self.li_monitor_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.li_monitor_start_btn = QPushButton("START MONITOR SCRAPE")
        self.li_monitor_start_btn.clicked.connect(self._do_li_monitor_scrape)
        btn_lay.addWidget(self.li_monitor_start_btn)
        l.addLayout(btn_lay)

        self.li_monitor_progress = QProgressBar()
        self.li_monitor_progress.setVisible(False)
        l.addWidget(self.li_monitor_progress)

        l.addStretch()
        return w

    # ── Reddit Sub-Tab Builders ────────────────────────────────────────────────

    def _build_reddit_subreddit_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("Scrape Subreddit")
        fl = QFormLayout()

        self.rd_sub_input = QLineEdit()
        self.rd_sub_input.setPlaceholderText("python, machinelearning, startups")
        fl.addRow("Subreddit(s):", self.rd_sub_input)

        self.rd_sub_sort_group = QButtonGroup()
        r_hot = QRadioButton("Hot")
        r_new = QRadioButton("New")
        r_top = QRadioButton("Top")
        r_hot.setChecked(True)
        self.rd_sub_sort_group.addButton(r_hot, 0)
        self.rd_sub_sort_group.addButton(r_new, 1)
        self.rd_sub_sort_group.addButton(r_top, 2)
        sl = QHBoxLayout()
        for b in [r_hot, r_new, r_top]:
            sl.addWidget(b)
        fl.addRow("Sort:", sl)

        self.rd_sub_time_group = QButtonGroup()
        r_day = QRadioButton("Day")
        r_week = QRadioButton("Week")
        r_month = QRadioButton("Month")
        r_year = QRadioButton("Year")
        r_all = QRadioButton("All")
        r_day.setChecked(True)
        self.rd_sub_time_group.addButton(r_day, 0)
        self.rd_sub_time_group.addButton(r_week, 1)
        self.rd_sub_time_group.addButton(r_month, 2)
        self.rd_sub_time_group.addButton(r_year, 3)
        self.rd_sub_time_group.addButton(r_all, 4)
        tl = QHBoxLayout()
        for b in [r_day, r_week, r_month, r_year, r_all]:
            tl.addWidget(b)
        time_label = QLabel("Time filter:")
        time_label.setToolTip(
            "Applies to all sort orders (Hot, New, Top). "
            "Filters posts by age: Day = last 24h, Week = last 7 days, etc."
        )
        fl.addRow(time_label, tl)

        self.rd_sub_max = QSpinBox()
        self.rd_sub_max.setRange(10, 1000)
        self.rd_sub_max.setValue(100)
        fl.addRow("Max posts:", self.rd_sub_max)

        self.rd_sub_depth = QSpinBox()
        self.rd_sub_depth.setRange(1, 10)
        self.rd_sub_depth.setValue(1)
        fl.addRow("Comment depth:", self.rd_sub_depth)

        self.rd_session_combo = QComboBox()
        self.rd_session_combo.setMinimumWidth(200)
        self._load_reddit_sessions()
        fl.addRow("Session:", self.rd_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.rd_sub_start_btn = QPushButton("START SCRAPE")
        self.rd_sub_start_btn.clicked.connect(self._do_reddit_scrape)
        btn_lay.addWidget(self.rd_sub_start_btn)
        l.addLayout(btn_lay)

        self.rd_progress = QProgressBar()
        self.rd_progress.setVisible(False)
        l.addWidget(self.rd_progress)

        l.addStretch()
        return w

    def _build_reddit_user_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("Scrape Reddit User")
        fl = QFormLayout()

        self.rd_user_input = QLineEdit()
        self.rd_user_input.setPlaceholderText("username1, username2")
        fl.addRow("User(s):", self.rd_user_input)

        self.rd_user_max = QSpinBox()
        self.rd_user_max.setRange(10, 500)
        self.rd_user_max.setValue(50)
        fl.addRow("Max posts:", self.rd_user_max)

        self.rd_user_session_combo = QComboBox()
        self.rd_user_session_combo.setMinimumWidth(200)
        fl.addRow("Session:", self.rd_user_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.rd_user_start_btn = QPushButton("START SCRAPE")
        self.rd_user_start_btn.clicked.connect(self._do_reddit_scrape)
        btn_lay.addWidget(self.rd_user_start_btn)
        l.addLayout(btn_lay)

        l.addStretch()
        return w

    def _build_reddit_search_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("Search Reddit")
        fl = QFormLayout()

        self.rd_search_input = QLineEdit()
        self.rd_search_input.setPlaceholderText("AI agents startup funding")
        fl.addRow("Query:", self.rd_search_input)

        self.rd_search_sub = QLineEdit()
        self.rd_search_sub.setPlaceholderText("all or subreddit name")
        fl.addRow("Subreddit:", self.rd_search_sub)

        self.rd_search_sort_group = QButtonGroup()
        r_rel = QRadioButton("Relevance")
        r_new = QRadioButton("New")
        r_top = QRadioButton("Top")
        r_rel.setChecked(True)
        self.rd_search_sort_group.addButton(r_rel, 0)
        self.rd_search_sort_group.addButton(r_new, 1)
        self.rd_search_sort_group.addButton(r_top, 2)
        sl = QHBoxLayout()
        for b in [r_rel, r_new, r_top]:
            sl.addWidget(b)
        fl.addRow("Sort:", sl)

        self.rd_search_time_group = QButtonGroup()
        r_hour = QRadioButton("Hour")
        r_day = QRadioButton("Day")
        r_week = QRadioButton("Week")
        r_month = QRadioButton("Month")
        r_year = QRadioButton("Year")
        r_all = QRadioButton("All")
        r_hour.setChecked(True)
        self.rd_search_time_group.addButton(r_hour, 0)
        self.rd_search_time_group.addButton(r_day, 1)
        self.rd_search_time_group.addButton(r_week, 2)
        self.rd_search_time_group.addButton(r_month, 3)
        self.rd_search_time_group.addButton(r_year, 4)
        self.rd_search_time_group.addButton(r_all, 5)
        tl = QHBoxLayout()
        for b in [r_hour, r_day, r_week, r_month, r_year, r_all]:
            tl.addWidget(b)
        fl.addRow("Time:", tl)

        self.rd_search_max = QSpinBox()
        self.rd_search_max.setRange(10, 500)
        self.rd_search_max.setValue(100)
        fl.addRow("Max results:", self.rd_search_max)

        self.rd_search_depth = QSpinBox()
        self.rd_search_depth.setRange(1, 10)
        self.rd_search_depth.setValue(1)
        fl.addRow("Comment depth:", self.rd_search_depth)

        self.rd_search_session_combo = QComboBox()
        self.rd_search_session_combo.setMinimumWidth(200)
        fl.addRow("Session:", self.rd_search_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.rd_search_start_btn = QPushButton("START SCRAPE")
        self.rd_search_start_btn.clicked.connect(self._do_reddit_scrape)
        btn_lay.addWidget(self.rd_search_start_btn)
        l.addLayout(btn_lay)

        l.addStretch()
        return w

    def _build_reddit_post_url_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("Scrape Single Post by URL")
        fl = QFormLayout()

        self.rd_post_url_input = QLineEdit()
        self.rd_post_url_input.setPlaceholderText("https://www.reddit.com/r/.../comments/...")
        fl.addRow("Post URL:", self.rd_post_url_input)

        self.rd_post_max_comments = QSpinBox()
        self.rd_post_max_comments.setRange(10, 500)
        self.rd_post_max_comments.setValue(100)
        fl.addRow("Max comments:", self.rd_post_max_comments)

        self.rd_post_depth = QSpinBox()
        self.rd_post_depth.setRange(1, 10)
        self.rd_post_depth.setValue(1)
        fl.addRow("Comment depth:", self.rd_post_depth)

        self.rd_post_sort_group = QButtonGroup()
        r_top = QRadioButton("Top")
        r_new = QRadioButton("New")
        r_top.setChecked(True)
        self.rd_post_sort_group.addButton(r_top, 0)
        self.rd_post_sort_group.addButton(r_new, 1)
        sl = QHBoxLayout()
        for b in [r_top, r_new]:
            sl.addWidget(b)
        fl.addRow("Sort:", sl)

        self.rd_post_session_combo = QComboBox()
        self.rd_post_session_combo.setMinimumWidth(200)
        self._load_reddit_sessions()
        fl.addRow("Session:", self.rd_post_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.rd_post_start_btn = QPushButton("START SCRAPE")
        self.rd_post_start_btn.clicked.connect(self._do_reddit_scrape)
        btn_lay.addWidget(self.rd_post_start_btn)
        l.addLayout(btn_lay)

        l.addStretch()
        return w

    # ── Twitter Sub-Tab Builders ──────────────────────────────────────────────

    def _build_twitter_search_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("Twitter Search")
        fl = QFormLayout()

        self.tw_search_input = QLineEdit()
        self.tw_search_input.setPlaceholderText("AI agents startup from:elonmusk lang:en")
        fl.addRow("Query:", self.tw_search_input)

        self.tw_search_type_group = QButtonGroup()
        r_top = QRadioButton("Top")
        r_latest = QRadioButton("Latest")
        r_media = QRadioButton("Media")
        r_top.setChecked(True)
        self.tw_search_type_group.addButton(r_top, 0)
        self.tw_search_type_group.addButton(r_latest, 1)
        self.tw_search_type_group.addButton(r_media, 2)
        tl = QHBoxLayout()
        for b in [r_top, r_latest, r_media]:
            tl.addWidget(b)
        fl.addRow("Type:", tl)

        self.tw_search_max = QSpinBox()
        self.tw_search_max.setRange(10, 1000)
        self.tw_search_max.setValue(100)
        fl.addRow("Max tweets:", self.tw_search_max)

        self.tw_session_combo = QComboBox()
        self.tw_session_combo.setMinimumWidth(200)
        self._load_twitter_sessions()
        fl.addRow("Session:", self.tw_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.tw_search_start_btn = QPushButton("START SCRAPE")
        self.tw_search_start_btn.clicked.connect(self._do_twitter_scrape)
        btn_lay.addWidget(self.tw_search_start_btn)
        l.addLayout(btn_lay)

        self.tw_progress = QProgressBar()
        self.tw_progress.setVisible(False)
        l.addWidget(self.tw_progress)

        l.addStretch()
        return w

    def _build_twitter_user_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("Twitter User Timeline")
        fl = QFormLayout()

        self.tw_user_input = QLineEdit()
        self.tw_user_input.setPlaceholderText("username1, username2")
        fl.addRow("Handle(s):", self.tw_user_input)

        self.tw_user_max = QSpinBox()
        self.tw_user_max.setRange(10, 500)
        self.tw_user_max.setValue(100)
        fl.addRow("Max tweets:", self.tw_user_max)

        self.tw_user_session_combo = QComboBox()
        self.tw_user_session_combo.setMinimumWidth(200)
        fl.addRow("Session:", self.tw_user_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.tw_user_start_btn = QPushButton("START SCRAPE")
        self.tw_user_start_btn.clicked.connect(self._do_twitter_scrape)
        btn_lay.addWidget(self.tw_user_start_btn)
        l.addLayout(btn_lay)

        l.addStretch()
        return w

    def _build_twitter_followers_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("Twitter Followers")
        fl = QFormLayout()

        self.tw_followers_input = QLineEdit()
        self.tw_followers_input.setPlaceholderText("target_username")
        fl.addRow("Target user:", self.tw_followers_input)

        self.tw_followers_max = QSpinBox()
        self.tw_followers_max.setRange(10, 1000)
        self.tw_followers_max.setValue(100)
        fl.addRow("Max followers:", self.tw_followers_max)

        self.tw_followers_session_combo = QComboBox()
        self.tw_followers_session_combo.setMinimumWidth(200)
        fl.addRow("Session:", self.tw_followers_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.tw_followers_start_btn = QPushButton("START SCRAPE")
        self.tw_followers_start_btn.clicked.connect(self._do_twitter_scrape)
        btn_lay.addWidget(self.tw_followers_start_btn)
        l.addLayout(btn_lay)

        l.addStretch()
        return w

    # ── Facebook Sub-Tab Builders ───────────────────────────────────────────────

    def _build_facebook_page_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("Scrape Facebook Page")
        fl = QFormLayout()

        self.fb_page_input = QLineEdit()
        self.fb_page_input.setPlaceholderText("https://www.facebook.com/pagename or pagename")
        fl.addRow("Page URL:", self.fb_page_input)

        self.fb_page_max = QSpinBox()
        self.fb_page_max.setRange(10, 200)
        self.fb_page_max.setValue(50)
        fl.addRow("Max posts:", self.fb_page_max)

        self.fb_page_comments_cb = QCheckBox("Include comments (slower)")
        fl.addRow("Comments:", self.fb_page_comments_cb)

        self.fb_chromedriver_path = QLineEdit()
        self.fb_chromedriver_path.setPlaceholderText("C:/chromedriver.exe (leave empty if in PATH)")
        fl.addRow("ChromeDriver:", self.fb_chromedriver_path)

        self.fb_page_session_combo = QComboBox()
        self.fb_page_session_combo.setMinimumWidth(200)
        self._load_facebook_sessions()
        fl.addRow("Session:", self.fb_page_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.fb_page_start_btn = QPushButton("START SCRAPE")
        self.fb_page_start_btn.clicked.connect(self._do_facebook_scrape)
        btn_lay.addWidget(self.fb_page_start_btn)
        l.addLayout(btn_lay)

        self.fb_progress = QProgressBar()
        self.fb_progress.setVisible(False)
        l.addWidget(self.fb_progress)

        l.addStretch()
        return w

    def _build_facebook_group_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        form = QGroupBox("Scrape Facebook Group")
        fl = QFormLayout()

        self.fb_group_input = QLineEdit()
        self.fb_group_input.setPlaceholderText("group_name or https://www.facebook.com/groups/...")
        fl.addRow("Group:", self.fb_group_input)

        self.fb_group_max = QSpinBox()
        self.fb_group_max.setRange(10, 200)
        self.fb_group_max.setValue(50)
        fl.addRow("Max posts:", self.fb_group_max)

        self.fb_group_session_combo = QComboBox()
        self.fb_group_session_combo.setMinimumWidth(200)
        fl.addRow("Session:", self.fb_group_session_combo)

        form.setLayout(fl)
        l.addWidget(form)

        btn_lay = QHBoxLayout()
        self.fb_group_start_btn = QPushButton("START SCRAPE")
        self.fb_group_start_btn.clicked.connect(self._do_facebook_scrape)
        btn_lay.addWidget(self.fb_group_start_btn)
        l.addLayout(btn_lay)

        l.addStretch()
        return w

    # ── LinkedIn Handlers ──────────────────────────────────────────────────────

    def _on_scrape_platform_changed(self, button_id: int):
        """Toggle between Instagram, LinkedIn, Reddit, Twitter, Facebook scrape content using stacked widget."""
        mapping = {
            0: ("instagram", 0),
            1: ("linkedin", 1),
            2: ("reddit", 2),
            3: ("twitter", 3),
            4: ("facebook", 4),
        }
        plat, idx = mapping.get(button_id, ("instagram", 0))
        self.scrape_platform = plat
        self.scrape_content_stack.setCurrentIndex(idx)

    def _do_li_scrape(self):
        url = self.li_url_input.text().strip()
        log.info("[USER] START LI SCRAPE clicked | url=%s", url)
        if not url or "linkedin.com" not in url:
            QMessageBox.warning(self, "Invalid URL", "Enter a valid LinkedIn post URL.")
            return

        tech_id = self.li_tech_group.id(self.li_tech_group.checkedButton())
        tech = "cookie" if tech_id == 0 else "playwright"
        lookback = self.li_lookback.value()
        max_comments = self.li_max_comments.value() if self.li_max_comments_cb.isChecked() else None
        vpn = self.li_vpn_cb.isChecked()
        session_name = self.li_session_combo.currentText()

        cookies = None
        if session_name:
            session = self.db.select_one("instagram_sessions", f"name=eq.{session_name}")
            if session:
                cookies = session.get("cookie_json")

        job = self.db.insert("instagram_scrape_jobs", {
            "scrape_technology": tech,
            "post_url": url,
            "comment_lookback_days": lookback,
            "max_comments": max_comments,
            "vpn_enabled": vpn,
            "session_name": session_name or None,
            "status": "pending",
            "platform": "linkedin",
        })

        log.info("[ACTION] LI scrape job created | job_id=%s", job["id"][:8])
        self.status_bar.showMessage(f"LI scrape job created: {job['id']}")
        self.li_post_progress.setVisible(True)
        self.li_post_progress.setRange(0, 0)

        self._current_job_id = job["id"]
        if tech == "cookie":
            worker = LinkedInCookieWorker(
                job["id"], url, cookies, lookback, max_comments, vpn
            )
        else:
            worker = LinkedInPlaywrightWorker(
                job["id"], url, cookies, lookback, max_comments, vpn
            )
        worker.progress.connect(self._on_li_scrape_progress)
        worker.result_ready.connect(self._on_li_scrape_done)
        worker.error.connect(self._on_li_scrape_error)
        worker.finished.connect(self._on_li_scrape_finished)
        worker.start()

    def _do_li_profile_scrape(self):
        url = self.li_profile_url_input.text().strip()
        log.info("[USER] START LI PROFILE SCRAPE clicked | url=%s", url)
        if not url or "linkedin.com" not in url:
            QMessageBox.warning(self, "Invalid URL", "Enter a valid LinkedIn profile URL.")
            return

        tech_id = self.li_profile_tech_group.id(self.li_profile_tech_group.checkedButton())
        tech = "cookie" if tech_id == 0 else "playwright"
        vpn = self.li_profile_vpn_cb.isChecked()
        session_name = self.li_profile_session_combo.currentText()

        cookies = None
        if session_name:
            session = self.db.select_one("instagram_sessions", f"name=eq.{session_name}")
            if session:
                cookies = session.get("cookie_json")

        job = self.db.insert("instagram_scrape_jobs", {
            "scrape_technology": tech,
            "post_url": url,
            "comment_lookback_days": 0,
            "max_comments": None,
            "vpn_enabled": vpn,
            "session_name": session_name or None,
            "status": "pending",
            "platform": "linkedin",
            "job_type": "profile",
        })

        log.info("[ACTION] LI profile job created | job_id=%s", job["id"][:8])
        self.status_bar.showMessage(f"LI profile job created: {job['id']}")
        self.li_profile_progress.setVisible(True)
        self.li_profile_progress.setRange(0, 0)

        self._current_job_id = job["id"]
        if tech == "cookie":
            worker = LinkedInCookieWorker(
                job["id"], url, cookies, 0, None, vpn
            )
        else:
            worker = LinkedInPlaywrightWorker(
                job["id"], url, cookies, 0, None, vpn
            )
        worker.progress.connect(self._on_li_scrape_progress)
        worker.result_ready.connect(self._on_li_scrape_done)
        worker.error.connect(self._on_li_scrape_error)
        worker.finished.connect(self._on_li_scrape_finished)
        worker.start()

    def _do_li_monitor_scrape(self):
        url = self.li_monitor_url_input.text().strip()
        log.info("[USER] START LI MONITOR SCRAPE clicked | url=%s", url)
        if not url or "linkedin.com" not in url:
            QMessageBox.warning(self, "Invalid URL", "Enter a valid LinkedIn profile/company URL.")
            return

        tech_id = self.li_monitor_tech_group.id(self.li_monitor_tech_group.checkedButton())
        tech = "cookie" if tech_id == 0 else "playwright"
        post_days = self.li_monitor_days.value()
        max_posts = self.li_monitor_max_posts.value()
        comment_days = self.li_monitor_comment_days.value()
        vpn = self.li_monitor_vpn_cb.isChecked()
        session_name = self.li_monitor_session_combo.currentText()

        cookies = None
        if session_name:
            session = self.db.select_one("instagram_sessions", f"name=eq.{session_name}")
            if session:
                cookies = session.get("cookie_json")

        job = self.db.insert("instagram_scrape_jobs", {
            "scrape_technology": tech,
            "post_url": url,
            "comment_lookback_days": comment_days,
            "max_comments": None,
            "vpn_enabled": vpn,
            "session_name": session_name or None,
            "status": "pending",
            "platform": "linkedin",
            "job_type": "monitor",
            "max_posts": max_posts,
        })

        log.info("[ACTION] LI monitor job created | job_id=%s", job["id"][:8])
        self.status_bar.showMessage(f"LI monitor job created: {job['id']}")
        self.li_monitor_progress.setVisible(True)
        self.li_monitor_progress.setRange(0, 0)

        self._current_job_id = job["id"]
        if tech == "cookie":
            worker = LinkedInCookieWorker(
                job["id"], url, cookies, comment_days, None, vpn
            )
        else:
            worker = LinkedInPlaywrightWorker(
                job["id"], url, cookies, comment_days, None, vpn
            )
        worker.progress.connect(self._on_li_scrape_progress)
        worker.result_ready.connect(self._on_li_scrape_done)
        worker.error.connect(self._on_li_scrape_error)
        worker.finished.connect(self._on_li_scrape_finished)
        worker.start()

    def _on_li_scrape_progress(self, msg: str):
        self.status_bar.showMessage(msg)

    def _on_li_scrape_done(self, result: dict):
        log.info("[LI SCRAPE DONE] job=%s posts=%s comments=%s",
                 result.get("job_id","")[:8], result.get("posts_found",0), result.get("comments_found",0))
        self.status_bar.showMessage(f"LI scrape complete — {result.get('comments_found',0)} comments")
        self._refresh_jobs()
        self.tabs.setCurrentIndex(3)
        self._refresh_watchlist()

    def _on_li_scrape_error(self, msg: str):
        log.info("[LI SCRAPE ERROR] %s", msg)
        QMessageBox.critical(self, "LI Scrape Error", msg)
        self.status_bar.showMessage(f"Error: {msg}")

    def _on_li_scrape_finished(self):
        self.li_post_progress.setVisible(False)
        self.li_profile_progress.setVisible(False)
        self.li_monitor_progress.setVisible(False)

    # ── Reddit Handlers ───────────────────────────────────────────────────────

    def _load_reddit_sessions(self):
        """Load Reddit sessions into combo boxes."""
        sessions = self.db.select("instagram_sessions", eq="platform=eq.reddit")
        self.rd_session_combo.clear()
        self.rd_session_combo.addItem("(No session — public only)", "")
        for s in sessions:
            self.rd_session_combo.addItem(s.get("name", s.get("id", "")[:8]), json.dumps(s))

    def _do_reddit_scrape(self):
        tab_idx = self.rd_scrape_sub_tabs.currentIndex()
        scrape_type_map = {0: "subreddit", 1: "user", 2: "search", 3: "post_url"}
        scrape_type = scrape_type_map.get(tab_idx, "subreddit")

        target = ""
        if scrape_type == "subreddit":
            target = self.rd_sub_input.text().strip()
        elif scrape_type == "user":
            target = self.rd_user_input.text().strip()
        elif scrape_type == "search":
            target = self.rd_search_input.text().strip()
        elif scrape_type == "post_url":
            target = self.rd_post_url_input.text().strip()

        if not target:
            QMessageBox.warning(self, "Missing Input", "Enter a target for scraping.")
            return

        log.info("[USER] START REDDIT SCRAPE | type=%s target=%s", scrape_type, target)

        sort_map = {0: "hot", 1: "new", 2: "top"}
        time_map = {0: "hour", 1: "day", 2: "week", 3: "month", 4: "year", 5: "all"}

        sort_order = "hot"
        time_filter = "all"
        max_posts = 100
        comment_depth = 1

        if scrape_type == "subreddit":
            sort_id = self.rd_sub_sort_group.id(self.rd_sub_sort_group.checkedButton())
            sort_order = sort_map.get(sort_id, "hot")
            time_id = self.rd_sub_time_group.id(self.rd_sub_time_group.checkedButton())
            time_filter = time_map.get(time_id, "day")
            max_posts = self.rd_sub_max.value()
            comment_depth = self.rd_sub_depth.value()
        elif scrape_type == "user":
            max_posts = self.rd_user_max.value()
        elif scrape_type == "search":
            sort_map_search = {0: "relevance", 1: "new", 2: "top"}
            sort_id = self.rd_search_sort_group.id(self.rd_search_sort_group.checkedButton())
            sort_order = sort_map_search.get(sort_id, "relevance")
            time_id = self.rd_search_time_group.id(self.rd_search_time_group.checkedButton())
            time_filter = time_map.get(time_id, "hour")
            max_posts = self.rd_search_max.value()
            comment_depth = self.rd_search_depth.value()
        elif scrape_type == "post_url":
            sort_map_post = {0: "top", 1: "new"}
            sort_id = self.rd_post_sort_group.id(self.rd_post_sort_group.checkedButton())
            sort_order = sort_map_post.get(sort_id, "top")
            max_posts = 1
            comment_depth = self.rd_post_depth.value()

        # Get session credentials
        session_data_raw = ""
        if scrape_type == "subreddit":
            session_data_raw = self.rd_session_combo.currentData()
        elif scrape_type == "user":
            session_data_raw = self.rd_user_session_combo.currentData()
        elif scrape_type == "search":
            session_data_raw = self.rd_search_session_combo.currentData()
        elif scrape_type == "post_url":
            session_data_raw = self.rd_post_session_combo.currentData()

        client_id = os.getenv("REDDIT_CLIENT_ID", "")
        client_secret = os.getenv("REDDIT_CLIENT_SECRET", "")
        username = os.getenv("REDDIT_USERNAME", "")
        password = os.getenv("REDDIT_PASSWORD", "")

        if session_data_raw:
            try:
                sess = json.loads(session_data_raw)
                cookie_json = sess.get("cookie_json", "{}")
                if cookie_json:
                    creds = json.loads(cookie_json)
                    client_id = creds.get("client_id", client_id)
                    client_secret = creds.get("client_secret", client_secret)
                    username = creds.get("username", username)
                    password = creds.get("password", password)
            except (json.JSONDecodeError, TypeError):
                pass

        if not client_id or not client_secret:
            QMessageBox.warning(
                self, "Missing Credentials",
                "Set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET in D:/vquil-api/.env\n"
                "Create a Reddit app at https://www.reddit.com/prefs/apps"
            )
            return

        # Create job
        job = self.db.insert("reddit_scrape_jobs", {
            "scrape_type": scrape_type,
            "target": target,
            "sort_order": sort_order,
            "time_filter": time_filter,
            "max_posts": max_posts,
            "status": "pending",
        })
        log.info("[ACTION] Reddit job created | job_id=%s", job["id"])

        from reddit_worker import RedditWorker
        self._active_rd_worker = RedditWorker(
            job_id=job["id"],
            scrape_type=scrape_type,
            target=target,
            sort_order=sort_order,
            time_filter=time_filter,
            max_posts=max_posts,
            comment_depth=comment_depth,
            client_id=client_id,
            client_secret=client_secret,
            username=username,
            password=password,
        )
        self._active_rd_worker.progress.connect(self._on_reddit_progress)
        self._active_rd_worker.result_ready.connect(self._on_reddit_done)
        self._active_rd_worker.error.connect(self._on_reddit_error)
        self._active_rd_worker.finished.connect(self._on_reddit_finished)
        self.rd_progress.setVisible(True)
        self.rd_progress.setValue(10)
        self.rd_sub_start_btn.setEnabled(False)
        self.rd_user_start_btn.setEnabled(False)
        self.rd_search_start_btn.setEnabled(False)
        self._active_rd_worker.start()

    def _on_reddit_progress(self, msg: str):
        self.rd_progress.setVisible(True)
        self.rd_progress.setValue(50)
        self.status_bar.showMessage(f"[Reddit] {msg}")

    def _on_reddit_done(self, result: dict):
        self.status_bar.showMessage(f"[Reddit] Done — {result['posts_found']} posts, {result['comments_found']} comments")
        QMessageBox.information(self, "Reddit Scrape Complete",
                                f"Posts: {result['posts_found']}\nComments: {result['comments_found']}")
        self._refresh_jobs()

    def _on_reddit_error(self, msg: str):
        self.status_bar.showMessage(f"[Reddit] Error: {msg}")
        QMessageBox.critical(self, "Reddit Scrape Error", msg)
        self._refresh_jobs()

    def _on_reddit_finished(self):
        self.rd_progress.setVisible(False)
        self.rd_sub_start_btn.setEnabled(True)
        self.rd_user_start_btn.setEnabled(True)
        self.rd_search_start_btn.setEnabled(True)

    # ── Twitter Handlers ──────────────────────────────────────────────────────

    def _load_twitter_sessions(self):
        """Load Twitter sessions into combo boxes."""
        sessions = self.db.select("instagram_sessions", eq="platform=eq.twitter")
        self.tw_session_combo.clear()
        self.tw_session_combo.addItem("(No session)", "")
        for s in sessions:
            self.tw_session_combo.addItem(s.get("name", s.get("id", "")[:8]), json.dumps(s))

    def _do_twitter_scrape(self):
        tab_idx = self.tw_scrape_sub_tabs.currentIndex()
        scrape_type_map = {0: "search", 1: "user", 2: "followers"}
        scrape_type = scrape_type_map.get(tab_idx, "search")

        target = ""
        if scrape_type == "search":
            target = self.tw_search_input.text().strip()
        elif scrape_type == "user":
            target = self.tw_user_input.text().strip()
        elif scrape_type == "followers":
            target = self.tw_followers_input.text().strip()

        if not target:
            QMessageBox.warning(self, "Missing Input", "Enter a target for scraping.")
            return

        log.info("[USER] START TWITTER SCRAPE | type=%s target=%s", scrape_type, target)

        result_type_map = {0: "Top", 1: "Latest", 2: "Media"}
        max_tweets = 100

        if scrape_type == "search":
            rt_id = self.tw_search_type_group.id(self.tw_search_type_group.checkedButton())
            result_type = result_type_map.get(rt_id, "Top")
            max_tweets = self.tw_search_max.value()
        elif scrape_type == "user":
            max_tweets = self.tw_user_max.value()
            result_type = "Top"
        else:
            max_tweets = self.tw_followers_max.value()
            result_type = "Top"

        # Create job
        job = self.db.insert("twitter_scrape_jobs", {
            "scrape_type": scrape_type,
            "target": target,
            "result_type": result_type,
            "max_tweets": max_tweets,
            "status": "pending",
        })
        log.info("[ACTION] Twitter job created | job_id=%s", job["id"])

        from twitter_worker import TwitterWorker
        self._active_tw_worker = TwitterWorker(
            job_id=job["id"],
            scrape_type=scrape_type,
            target=target,
            result_type=result_type,
            max_tweets=max_tweets,
        )
        self._active_tw_worker.progress.connect(self._on_twitter_progress)
        self._active_tw_worker.result_ready.connect(self._on_twitter_done)
        self._active_tw_worker.error.connect(self._on_twitter_error)
        self._active_tw_worker.finished.connect(self._on_twitter_finished)
        self.tw_progress.setVisible(True)
        self.tw_progress.setValue(10)
        self.tw_search_start_btn.setEnabled(False)
        self.tw_user_start_btn.setEnabled(False)
        self.tw_followers_start_btn.setEnabled(False)
        self._active_tw_worker.start()

    def _on_twitter_progress(self, msg: str):
        self.tw_progress.setVisible(True)
        self.tw_progress.setValue(50)
        self.status_bar.showMessage(f"[Twitter] {msg}")

    def _on_twitter_done(self, result: dict):
        self.status_bar.showMessage(f"[Twitter] Done — {result['tweets_found']} tweets, {result['users_found']} users")
        QMessageBox.information(self, "Twitter Scrape Complete",
                                f"Tweets: {result['tweets_found']}\nUsers: {result['users_found']}")
        self._refresh_jobs()

    def _on_twitter_error(self, msg: str):
        self.status_bar.showMessage(f"[Twitter] Error: {msg}")
        QMessageBox.critical(self, "Twitter Scrape Error", msg)
        self._refresh_jobs()

    def _on_twitter_finished(self):
        self.tw_progress.setVisible(False)
        self.tw_search_start_btn.setEnabled(True)
        self.tw_user_start_btn.setEnabled(True)
        self.tw_followers_start_btn.setEnabled(True)

    # ── Facebook Handlers ─────────────────────────────────────────────────────

    def _load_facebook_sessions(self):
        """Load Facebook sessions into combo boxes."""
        sessions = self.db.select("instagram_sessions", eq="platform=eq.facebook")
        self.fb_page_session_combo.clear()
        self.fb_page_session_combo.addItem("(No session)", "")
        for s in sessions:
            self.fb_page_session_combo.addItem(s.get("name", s.get("id", "")[:8]), json.dumps(s))

    def _do_facebook_scrape(self):
        tab_idx = self.fb_scrape_sub_tabs.currentIndex()
        scrape_type = "page" if tab_idx == 0 else "group"

        target = ""
        if scrape_type == "page":
            target = self.fb_page_input.text().strip()
        else:
            target = self.fb_group_input.text().strip()

        if not target:
            QMessageBox.warning(self, "Missing Input", "Enter a page/group for scraping.")
            return

        log.info("[USER] START FACEBOOK SCRAPE | type=%s target=%s", scrape_type, target)

        max_posts = self.fb_page_max.value() if scrape_type == "page" else self.fb_group_max.value()
        scrape_comments = self.fb_page_comments_cb.isChecked() if scrape_type == "page" else False
        chromedriver = self.fb_chromedriver_path.text().strip()

        session_data_raw = self.fb_page_session_combo.currentData()
        cookies_json = ""
        if session_data_raw:
            try:
                sess = json.loads(session_data_raw)
                cookies_json = sess.get("cookie_json", "{}")
            except (json.JSONDecodeError, TypeError):
                pass

        if not cookies_json:
            QMessageBox.warning(
                self, "Missing Session",
                "Facebook scraping requires a logged-in session.\n"
                "Add cookies in the Sessions tab first."
            )
            return

        # Create job
        job = self.db.insert("facebook_scrape_jobs", {
            "scrape_type": scrape_type,
            "target": target,
            "max_posts": max_posts,
            "scrape_comments": 1 if scrape_comments else 0,
            "status": "pending",
        })
        log.info("[ACTION] Facebook job created | job_id=%s", job["id"])

        from facebook_worker import FacebookWorker
        self._active_fb_worker = FacebookWorker(
            job_id=job["id"],
            scrape_type=scrape_type,
            target=target,
            max_posts=max_posts,
            scrape_comments=scrape_comments,
            cookies_json=cookies_json,
            chromedriver_path=chromedriver,
        )
        self._active_fb_worker.progress.connect(self._on_facebook_progress)
        self._active_fb_worker.result_ready.connect(self._on_facebook_done)
        self._active_fb_worker.error.connect(self._on_facebook_error)
        self._active_fb_worker.finished.connect(self._on_facebook_finished)
        self.fb_progress.setVisible(True)
        self.fb_progress.setValue(10)
        self.fb_page_start_btn.setEnabled(False)
        self.fb_group_start_btn.setEnabled(False)
        self._active_fb_worker.start()

    def _on_facebook_progress(self, msg: str):
        self.fb_progress.setVisible(True)
        self.fb_progress.setValue(50)
        self.status_bar.showMessage(f"[Facebook] {msg}")

    def _on_facebook_done(self, result: dict):
        self.status_bar.showMessage(f"[Facebook] Done — {result['posts_found']} posts, {result['comments_found']} comments")
        QMessageBox.information(self, "Facebook Scrape Complete",
                                f"Posts: {result['posts_found']}\nComments: {result['comments_found']}")
        self._refresh_jobs()

    def _on_facebook_error(self, msg: str):
        self.status_bar.showMessage(f"[Facebook] Error: {msg}")
        QMessageBox.critical(self, "Facebook Scrape Error", msg)
        self._refresh_jobs()

    def _on_facebook_finished(self):
        self.fb_progress.setVisible(False)
        self.fb_page_start_btn.setEnabled(True)
        self.fb_group_start_btn.setEnabled(True)

    def _refresh_jobs(self):
        all_jobs = []
        plat_label = {"instagram": "IG", "linkedin": "LI", "reddit": "RD", "twitter": "TW", "facebook": "FB"}

        # IG/LI jobs
        ig_jobs = self.db.select(
            "instagram_scrape_jobs",
            select="id,scrape_technology,post_url,status,comments_found,replies_found,created_at,platform",
            order="created_at.desc"
        )
        for j in ig_jobs:
            all_jobs.append({
                "id": j["id"],
                "type": j.get("scrape_technology", "post"),
                "target": j.get("post_url", "")[:60],
                "status": j["status"],
                "platform": j.get("platform", "instagram"),
                "found": f"{j.get('comments_found', 0)} / {j.get('replies_found', 0)}",
                "created": j["created_at"][:16].replace("T", " ") if j.get("created_at") else "",
            })

        # Reddit jobs
        rd_jobs = self.db.select(
            "reddit_scrape_jobs",
            select="id,scrape_type,target,status,posts_found,comments_found,created_at",
            order="created_at.desc"
        )
        for j in rd_jobs:
            all_jobs.append({
                "id": j["id"],
                "type": j.get("scrape_type", "subreddit"),
                "target": j.get("target", "")[:60],
                "status": j["status"],
                "platform": "reddit",
                "found": f"{j.get('posts_found', 0)} / {j.get('comments_found', 0)}",
                "created": j["created_at"][:16].replace("T", " ") if j.get("created_at") else "",
            })

        # Twitter jobs
        tw_jobs = self.db.select(
            "twitter_scrape_jobs",
            select="id,scrape_type,target,status,tweets_found,users_found,created_at",
            order="created_at.desc"
        )
        for j in tw_jobs:
            all_jobs.append({
                "id": j["id"],
                "type": j.get("scrape_type", "search"),
                "target": j.get("target", "")[:60],
                "status": j["status"],
                "platform": "twitter",
                "found": f"{j.get('tweets_found', 0)} / {j.get('users_found', 0)}",
                "created": j["created_at"][:16].replace("T", " ") if j.get("created_at") else "",
            })

        # Facebook jobs
        fb_jobs = self.db.select(
            "facebook_scrape_jobs",
            select="id,scrape_type,target,status,posts_found,comments_found,created_at",
            order="created_at.desc"
        )
        for j in fb_jobs:
            all_jobs.append({
                "id": j["id"],
                "type": j.get("scrape_type", "page"),
                "target": j.get("target", "")[:60],
                "status": j["status"],
                "platform": "facebook",
                "found": f"{j.get('posts_found', 0)} / {j.get('comments_found', 0)}",
                "created": j["created_at"][:16].replace("T", " ") if j.get("created_at") else "",
            })

        # Sort by created desc
        all_jobs.sort(key=lambda x: x["created"], reverse=True)

        self.jobs_table.setRowCount(len(all_jobs))
        for i, j in enumerate(all_jobs):
            self.jobs_table.setItem(i, 0, QTableWidgetItem(str(j["id"])[:8]))
            self.jobs_table.setItem(i, 1, QTableWidgetItem(j["type"]))
            self.jobs_table.setItem(i, 2, QTableWidgetItem(j["target"]))
            self.jobs_table.setItem(i, 3, QTableWidgetItem(j["status"]))
            self.jobs_table.setItem(i, 4, QTableWidgetItem(plat_label.get(j["platform"], j["platform"])))
            self.jobs_table.setItem(i, 5, QTableWidgetItem(j["found"]))
            self.jobs_table.setItem(i, 6, QTableWidgetItem(j["created"]))

    def _on_job_row_clicked(self, item: QTableWidgetItem):
        row = item.row()
        job_id = self.jobs_table.item(row, 0).text()
        # Find full job id from the table
        jobs = self.db.select(
            "instagram_scrape_jobs", select="id",
            order="created_at.desc"
        )
        full_id = None
        for j in jobs:
            if str(j["id"])[:8] == job_id:
                full_id = j["id"]
                break
        if full_id:
            self._current_job_id = full_id
            self._load_results(full_id)
            self.tabs.setCurrentIndex(2)

    # ── Sessions Tab ───────────────────────────────────────────────────────────

    def _build_sessions_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        # ── Platform selector ────────────────────────────────────────────────
        plat_lay = QHBoxLayout()
        plat_lay.addWidget(QLabel("Platform:"))
        self.sess_platform_group = QButtonGroup()
        r_ig = QRadioButton("Instagram")
        r_li = QRadioButton("LinkedIn")
        r_ig.setChecked(True)
        self.sess_platform_group.addButton(r_ig, 1)
        self.sess_platform_group.addButton(r_li, 2)
        self.sess_platform_group.idClicked.connect(self._on_sess_platform_changed)
        plat_lay.addWidget(r_ig)
        plat_lay.addWidget(r_li)
        plat_lay.addStretch()
        l.addLayout(plat_lay)

        # ── Instagram Section ────────────────────────────────────────────────
        self.ig_sess_widget = QWidget()
        ig_l = QVBoxLayout(self.ig_sess_widget)

        form_ig = QGroupBox("Add / Update Instagram Session")
        fl_ig = QFormLayout()

        self.ig_sess_name = QLineEdit()
        self.ig_sess_name.setPlaceholderText("e.g. Main Account")
        fl_ig.addRow("Session Name:", self.ig_sess_name)

        self.ig_sess_cookies = QTextEdit()
        self.ig_sess_cookies.setPlaceholderText('Paste Instagram cookies JSON here\ne.g. {"sessionid": "abc...", "csrftoken": "xyz..."}')
        self.ig_sess_cookies.setMinimumHeight(120)
        fl_ig.addRow("Cookies (JSON):", self.ig_sess_cookies)

        save_ig_btn = QPushButton("Save Instagram Session")
        save_ig_btn.clicked.connect(self._save_ig_session)
        fl_ig.addRow("", save_ig_btn)
        form_ig.setLayout(fl_ig)
        ig_l.addWidget(form_ig)

        ig_l.addWidget(QLabel("Saved Instagram Sessions:"))
        self.ig_sess_table = QTableWidget()
        self.ig_sess_table.setColumnCount(3)
        self.ig_sess_table.setHorizontalHeaderLabels(["Name", "Created", "Actions"])
        self.ig_sess_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.ig_sess_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        ig_l.addWidget(self.ig_sess_table)
        l.addWidget(self.ig_sess_widget)

        # ── LinkedIn Section ────────────────────────────────────────────────
        self.li_sess_widget = QWidget()
        li_l = QVBoxLayout(self.li_sess_widget)

        form_li = QGroupBox("Add / Update LinkedIn Session")
        fl_li = QFormLayout()

        self.li_sess_name = QLineEdit()
        self.li_sess_name.setPlaceholderText("e.g. Work Account")
        fl_li.addRow("Session Name:", self.li_sess_name)

        self.li_sess_cookies = QTextEdit()
        self.li_sess_cookies.setPlaceholderText('Paste LinkedIn cookies JSON here\ne.g. {"li_at": "abc...", "JSESSIONID": "xyz..."}')
        self.li_sess_cookies.setMinimumHeight(120)
        fl_li.addRow("Cookies (JSON):", self.li_sess_cookies)

        save_li_btn = QPushButton("Save LinkedIn Session")
        save_li_btn.clicked.connect(self._save_li_session)
        fl_li.addRow("", save_li_btn)
        form_li.setLayout(fl_li)
        li_l.addWidget(form_li)

        li_l.addWidget(QLabel("Saved LinkedIn Sessions:"))
        self.li_sess_table = QTableWidget()
        self.li_sess_table.setColumnCount(3)
        self.li_sess_table.setHorizontalHeaderLabels(["Name", "Created", "Actions"])
        self.li_sess_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.li_sess_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        li_l.addWidget(self.li_sess_table)
        l.addWidget(self.li_sess_widget)

        # Hide LI section initially
        self.li_sess_widget.setVisible(False)

        print("[BUILD] Sessions tab built, Save buttons wired", flush=True)
        self.sessions_tab = w

    def _refresh_sessions(self):
        # Load IG sessions — instagram_sessions table, no platform filter needed
        ig_sessions = self.db.select(
            "instagram_sessions",
            select="id,name,created_at",
            order="created_at.desc"
        )
        self.ig_sess_table.setRowCount(len(ig_sessions))
        for i, s in enumerate(ig_sessions):
            self.ig_sess_table.setItem(i, 0, QTableWidgetItem(s["name"]))
            self.ig_sess_table.setItem(i, 1, QTableWidgetItem(s["created_at"][:16].replace("T", " ")))
            btn = QPushButton("Delete")
            btn.clicked.connect(lambda _, sid=s["id"], nm=s["name"]: self._delete_session(sid, nm))
            self.ig_sess_table.setCellWidget(i, 2, btn)

        # Load LI sessions — platform column not yet added; show empty until linkedin_sessions table exists
        li_sessions = []
        self.li_sess_table.setRowCount(len(li_sessions))
        for i, s in enumerate(li_sessions):
            self.li_sess_table.setItem(i, 0, QTableWidgetItem(s["name"]))
            self.li_sess_table.setItem(i, 1, QTableWidgetItem(s["created_at"][:16].replace("T", " ")))
            btn = QPushButton("Delete")
            btn.clicked.connect(lambda _, sid=s["id"], nm=s["name"]: self._delete_session(sid, nm))
            self.li_sess_table.setCellWidget(i, 2, btn)

        # Refresh IG scrape tab dropdowns
        self.session_combo.clear()
        self.session_combo.addItem("— No session —")
        for s in ig_sessions:
            self.session_combo.addItem(s["name"])

        self.monitor_session_combo.clear()
        self.monitor_session_combo.addItem("— No session —")
        for s in ig_sessions:
            self.monitor_session_combo.addItem(s["name"])

        # Refresh LI scrape tab dropdowns
        self.li_session_combo.clear()
        self.li_session_combo.addItem("— No session —")
        for s in li_sessions:
            self.li_session_combo.addItem(s["name"])

        self.li_profile_session_combo.clear()
        self.li_profile_session_combo.addItem("— No session —")
        for s in li_sessions:
            self.li_profile_session_combo.addItem(s["name"])

        self.li_monitor_session_combo.clear()
        self.li_monitor_session_combo.addItem("— No session —")
        for s in li_sessions:
            self.li_monitor_session_combo.addItem(s["name"])

    def _save_ig_session(self):
        name = self.ig_sess_name.text().strip()
        cookie_text = self.ig_sess_cookies.toPlainText().strip()
        log.info("[USER] Save IG session | name='%s'", name)

        if not name:
            QMessageBox.warning(self, "Missing Name", "Enter a session name.")
            return
        if not cookie_text:
            QMessageBox.warning(self, "Missing Cookies", "Paste your Instagram cookies JSON.")
            return

        try:
            cookies_raw = json.loads(cookie_text)
            if isinstance(cookies_raw, dict):
                cookies = cookies_raw
            elif isinstance(cookies_raw, list):
                cookies = {}
                for item in cookies_raw:
                    if isinstance(item, dict) and "name" in item and "value" in item:
                        cookies[item["name"]] = item["value"]
                if not cookies:
                    QMessageBox.warning(self, "Invalid Cookies Format",
                        "Could not parse cookies. Use:\n"
                        '  { "sessionid": "...", "csrftoken": "..." }\n\n'
                        'Or: [{\"name\": \"sessionid\", \"value\": \"...\"}, ...]')
                    return
            else:
                QMessageBox.warning(self, "Invalid Cookies Format",
                    "Cookies must be a JSON object or array.")
                return
        except Exception as e:
            QMessageBox.warning(self, "Invalid JSON", f"Cookies must be valid JSON.\n\nError: {e}")
            return

        try:
            self.db.upsert("instagram_sessions", {
                "name": name,
                "cookie_json": cookies,
                "platform": "instagram",
            })
            log.info("[ACTION] IG session saved | name=%s", name)
            self.status_bar.showMessage(f"Session '{name}' saved.")
            self.ig_sess_name.clear()
            self.ig_sess_cookies.clear()
            self._refresh_sessions()
        except Exception as e:
            log.error("[ERROR] Failed to save IG session: %s", e)
            QMessageBox.critical(self, "Error", f"Failed to save session:\n{e}")

    def _save_li_session(self):
        name = self.li_sess_name.text().strip()
        cookie_text = self.li_sess_cookies.toPlainText().strip()
        log.info("[USER] Save LI session | name='%s'", name)

        if not name:
            QMessageBox.warning(self, "Missing Name", "Enter a session name.")
            return
        if not cookie_text:
            QMessageBox.warning(self, "Missing Cookies", "Paste your LinkedIn cookies JSON.")
            return

        try:
            cookies_raw = json.loads(cookie_text)
            if isinstance(cookies_raw, dict):
                cookies = cookies_raw
            elif isinstance(cookies_raw, list):
                cookies = {}
                for item in cookies_raw:
                    if isinstance(item, dict) and "name" in item and "value" in item:
                        cookies[item["name"]] = item["value"]
                if not cookies:
                    QMessageBox.warning(self, "Invalid Cookies Format",
                        "Could not parse cookies. Use:\n"
                        '  { "li_at": "...", "JSESSIONID": "..." }\n\n'
                        'Or: [{\"name\": \"li_at\", \"value\": \"...\"}, ...]')
                    return
            else:
                QMessageBox.warning(self, "Invalid Cookies Format",
                    "Cookies must be a JSON object or array.")
                return
        except Exception as e:
            QMessageBox.warning(self, "Invalid JSON", f"Cookies must be valid JSON.\n\nError: {e}")
            return

        try:
            self.db.upsert("instagram_sessions", {
                "name": name,
                "cookie_json": cookies,
                "platform": "linkedin",
            })
            log.info("[ACTION] LI session saved | name=%s", name)
            self.status_bar.showMessage(f"Session '{name}' saved.")
            self.li_sess_name.clear()
            self.li_sess_cookies.clear()
            self._refresh_sessions()
        except Exception as e:
            log.error("[ERROR] Failed to save LI session: %s", e)
            QMessageBox.critical(self, "Error", f"Failed to save session:\n{e}")

    def _delete_session(self, sid: str, name: str):
        log.info("[USER] Delete session clicked | name=%s sid=%s", name, sid[:8])
        _handler.flush()
        if QMessageBox.question(self, "Delete Session", f"Delete '{name}'?") == QMessageBox.StandardButton.Yes:
            self.db.delete("instagram_sessions", f"id=eq.{sid}")
            self.status_bar.showMessage(f"Session '{name}' deleted.")
            self._refresh_sessions()

    def _on_sess_platform_changed(self):
        btn_id = self.sess_platform_group.checkedId()
        if btn_id == 1:
            self.ig_sess_widget.setVisible(True)
            self.li_sess_widget.setVisible(False)
        else:
            self.ig_sess_widget.setVisible(False)
            self.li_sess_widget.setVisible(True)

    # ── Results Tab ─────────────────────────────────────────────────────────────

    def _build_results_tab(self):
        self.results_tabs = QTabWidget()

        # ── Comments Sub-Tab ──────────────────────────────────────────────────
        comments_w = QWidget()
        cl = QVBoxLayout(comments_w)

        h = QHBoxLayout()
        h.addWidget(QLabel("Job:"))
        self.results_job_combo = QComboBox()
        self.results_job_combo.setMinimumWidth(400)
        self.results_job_combo.currentIndexChanged.connect(self._on_result_job_changed)
        h.addWidget(self.results_job_combo)
        h.addStretch()
        cl.addLayout(h)

        self.stats_lbl = QLabel("")
        cl.addWidget(self.stats_lbl)

        self.filter_group = QButtonGroup()
        filter_lay = QHBoxLayout()
        self.filter_btns: list[QRadioButton] = []
        for idx, label in enumerate(["All", "Enriched", "Unenriched"]):
            btn = QRadioButton(label)
            self.filter_group.addButton(btn, idx + 1)
            filter_lay.addWidget(btn)
            self.filter_btns.append(btn)
            if label == "All":
                btn.setChecked(True)
        self.filter_group.idClicked.connect(self._apply_filter)
        cl.addLayout(filter_lay)

        self.results_area = QScrollArea()
        self.results_area.setWidgetResizable(True)
        self.results_area.setMinimumHeight(400)
        self.results_cards = QWidget()
        self.results_cards_lay = QVBoxLayout(self.results_cards)
        self.results_area.setWidget(self.results_cards)
        cl.addWidget(self.results_area)

        # ── Leads Sub-Tab ─────────────────────────────────────────────────────
        leads_w = QWidget()
        ll = QVBoxLayout(leads_w)

        leads_toolbar = QHBoxLayout()
        leads_toolbar.addWidget(QLabel("Enriched profiles that passed ICP filter:"))
        leads_toolbar.addStretch()
        self.bulk_enrich_btn = QPushButton("Refresh Leads")
        self.bulk_enrich_btn.setStyleSheet(
            "background: #3B82F6; color: #fff; font-weight: bold; "
            "padding: 4px 12px; border-radius: 4px;"
        )
        self.bulk_enrich_btn.clicked.connect(self._load_leads)
        leads_toolbar.addWidget(self.bulk_enrich_btn)
        ll.addLayout(leads_toolbar)

        self.leads_table = QTableWidget()
        self.leads_table.setColumnCount(6)
        self.leads_table.setHorizontalHeaderLabels(
            ["Name", "Platform", "Email(s)", "Phone(s)", "Signals", "Status"]
        )
        self.leads_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.leads_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.leads_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.leads_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.leads_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.leads_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        ll.addWidget(self.leads_table)

        self.results_tabs.addTab(comments_w, "Comments")
        self.results_tabs.addTab(leads_w, "Leads")
        self.results_tabs.currentChanged.connect(self._on_results_subtab_changed)

        self.results_tab = self.results_tabs

        # ── Watchlist Tab ────────────────────────────────────────────────────
        self._build_watchlist_tab()

    # ── Watchlist Tab ─────────────────────────────────────────────────────────

    def _build_watchlist_tab(self):
        w = QWidget()
        l = QVBoxLayout(w)

        l.addWidget(QLabel("Previously Scraped Posts:"))

        self.watchlist_table = QTableWidget()
        self.watchlist_table.setColumnCount(5)
        self.watchlist_table.setHorizontalHeaderLabels(
            ["Post URL", "Shortcode", "Posted Date", "Comments", "Actions"]
        )
        self.watchlist_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.watchlist_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.watchlist_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        l.addWidget(self.watchlist_table)

        self.watchlist_tab = w

    # ── ICP Config Tab ─────────────────────────────────────────────────────────

    def _build_icp_tab(self):
        self.icp_tab = QWidget()
        lay = QVBoxLayout(self.icp_tab)
        lay.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        lay.addWidget(scroll)

        container = QWidget()
        v = QVBoxLayout(container)
        scroll.setWidget(container)

        title_lbl = QLabel("ICP Configuration")
        title_lbl.setStyleSheet("color: #3B82F6; font-size: 20px; font-weight: bold;")
        v.addWidget(title_lbl)

        sub_lbl = QLabel("ICP defines who gets enriched")
        sub_lbl.setStyleSheet("color: #9ca3af; font-size: 12px;")
        v.addWidget(sub_lbl)
        v.addSpacing(5)

        # ── Group 1: Industries ───────────────────────────────────────────────
        g_ind = QGroupBox("Industries")
        f_ind = QFormLayout(g_ind)
        self.icp_industries_edit = QLineEdit()
        self.icp_industries_edit.setPlaceholderText("e.g. Technology, Healthcare")
        f_ind.addRow("Industries (comma-sep):", self.icp_industries_edit)
        self.icp_excl_industries_edit = QLineEdit()
        self.icp_excl_industries_edit.setPlaceholderText("e.g. Government, Non-profit")
        f_ind.addRow("Exclude Industries:", self.icp_excl_industries_edit)
        v.addWidget(g_ind)

        # ── Group 2: Company ───────────────────────────────────────────────────
        g_comp = QGroupBox("Company")
        f_comp = QFormLayout(g_comp)
        self.icp_size_min_edit = QSpinBox()
        self.icp_size_min_edit.setRange(0, 99999)
        self.icp_size_min_edit.setPrefix(" ")
        f_comp.addRow("Company Size Min:", self.icp_size_min_edit)
        self.icp_size_max_edit = QSpinBox()
        self.icp_size_max_edit.setRange(0, 99999)
        self.icp_size_max_edit.setPrefix(" ")
        f_comp.addRow("Company Size Max:", self.icp_size_max_edit)
        self.icp_funding_edit = QLineEdit()
        self.icp_funding_edit.setPlaceholderText("e.g. Series A, Series B")
        f_comp.addRow("Funding Stages (comma-sep):", self.icp_funding_edit)
        v.addWidget(g_comp)

        # ── Group 3: Geography ─────────────────────────────────────────────────
        g_geo = QGroupBox("Geography")
        f_geo = QFormLayout(g_geo)
        self.icp_countries_edit = QLineEdit()
        self.icp_countries_edit.setPlaceholderText("e.g. US, UK, CA")
        f_geo.addRow("Countries (comma-sep):", self.icp_countries_edit)
        self.icp_excl_countries_edit = QLineEdit()
        self.icp_excl_countries_edit.setPlaceholderText("e.g. CN, RU")
        f_geo.addRow("Exclude Countries:", self.icp_excl_countries_edit)
        v.addWidget(g_geo)

        # ── Group 4: Titles ─────────────────────────────────────────────────────
        g_titles = QGroupBox("Titles")
        f_titles = QFormLayout(g_titles)
        self.icp_title_kw_edit = QLineEdit()
        self.icp_title_kw_edit.setPlaceholderText("e.g. CTO, VP Engineering")
        f_titles.addRow("Include Title Keywords:", self.icp_title_kw_edit)
        self.icp_excl_title_kw_edit = QLineEdit()
        self.icp_excl_title_kw_edit.setPlaceholderText("e.g. Intern, Junior")
        f_titles.addRow("Exclude Title Keywords:", self.icp_excl_title_kw_edit)
        self.icp_excl_companies_edit = QLineEdit()
        self.icp_excl_companies_edit.setPlaceholderText("e.g. Acme Corp, SpamCo")
        f_titles.addRow("Exclude Companies:", self.icp_excl_companies_edit)
        v.addWidget(g_titles)

        # ── Group 5: ICP Raw / Notes ───────────────────────────────────────────
        g_raw = QGroupBox("ICP Raw / Notes")
        f_raw = QFormLayout(g_raw)
        self.icp_raw_edit = QTextEdit()
        self.icp_raw_edit.setMinimumHeight(120)
        self.icp_raw_edit.setPlaceholderText("Free-form notes about your ideal customer profile...")
        f_raw.addRow(self.icp_raw_edit)
        v.addWidget(g_raw)

        v.addStretch()

        save_btn = QPushButton("Save ICP Config")
        save_btn.setFixedHeight(40)
        save_btn.clicked.connect(self._save_icp_config)
        v.addWidget(save_btn)

    def _build_war_room_tab(self):
        self.war_room_tab = WarRoomView(self.db)

    def _refresh_icp_config(self):
        rows = self.db.select(
            "quantrix_icp_configs",
            select="*",
            order="id.asc",
        )
        if not rows:
            # Create default row
            default = {
                "industries": "", "exclude_industries": "",
                "company_size_min": 0, "company_size_max": 0,
                "funding_stages": "", "countries": "",
                "exclude_countries": "", "include_title_keywords": "",
                "exclude_title_keywords": "", "exclude_companies": "",
                "icp_raw_text": "",
            }
            self.db.insert("quantrix_icp_configs", default)
            rows = self.db.select("quantrix_icp_configs", select="*", order="id.asc")
        row = rows[0]

        def _split(val):
            return [v.strip() for v in (val or "").split(",") if v.strip()]

        self.icp_industries_edit.setText(", ".join(_split(row.get("industries", ""))))
        self.icp_excl_industries_edit.setText(", ".join(_split(row.get("exclude_industries", ""))))
        self.icp_size_min_edit.setValue(row.get("company_size_min", 0) or 0)
        self.icp_size_max_edit.setValue(row.get("company_size_max", 0) or 0)
        self.icp_funding_edit.setText(", ".join(_split(row.get("funding_stages", ""))))
        self.icp_countries_edit.setText(", ".join(_split(row.get("countries", ""))))
        self.icp_excl_countries_edit.setText(", ".join(_split(row.get("exclude_countries", ""))))
        self.icp_title_kw_edit.setText(", ".join(_split(row.get("include_title_keywords", ""))))
        self.icp_excl_title_kw_edit.setText(", ".join(_split(row.get("exclude_title_keywords", ""))))
        self.icp_excl_companies_edit.setText(", ".join(_split(row.get("exclude_companies", ""))))
        self.icp_raw_edit.setPlainText(row.get("icp_raw_text", "") or "")

    def _load_icp_config(self) -> "ICPConfig":
        """Load ICP config from Supabase and return ICPConfig object."""
        from enrichment.filter_engine import ICPConfig
        try:
            rows = self.db.select(
                "quantrix_icp_configs",
                select="*",
                order="id.asc",
            )
            if not rows:
                return ICPConfig()
            row = rows[0]

            def _split(val):
                return [v.strip() for v in (val or "").split(",") if v.strip()]

            return ICPConfig(
                industries=_split(row.get("industries", "")),
                exclude_industries=_split(row.get("exclude_industries", "")),
                company_size_min=row.get("company_size_min", 0) or 0,
                company_size_max=row.get("company_size_max", 999999) or 999999,
                funding_stages=_split(row.get("funding_stages", "")),
                countries=_split(row.get("countries", "")),
                exclude_countries=_split(row.get("exclude_countries", "")),
                include_title_keywords=_split(row.get("include_title_keywords", "")),
                exclude_title_keywords=_split(row.get("exclude_title_keywords", "")),
                exclude_companies=_split(row.get("exclude_companies", "")),
                icp_raw_text=row.get("icp_raw_text", "") or "",
            )
        except Exception:
            return ICPConfig()

    def _save_icp_config(self):
        def _join(ed):
            return ",".join([v.strip() for v in ed.text().split(",") if v.strip()])

        data = {
            "industries": _join(self.icp_industries_edit),
            "exclude_industries": _join(self.icp_excl_industries_edit),
            "company_size_min": self.icp_size_min_edit.value(),
            "company_size_max": self.icp_size_max_edit.value(),
            "funding_stages": _join(self.icp_funding_edit),
            "countries": _join(self.icp_countries_edit),
            "exclude_countries": _join(self.icp_excl_countries_edit),
            "include_title_keywords": _join(self.icp_title_kw_edit),
            "exclude_title_keywords": _join(self.icp_excl_title_kw_edit),
            "exclude_companies": _join(self.icp_excl_companies_edit),
            "icp_raw_text": self.icp_raw_edit.toPlainText(),
        }
        try:
            rows = self.db.select("quantrix_icp_configs", select="id", order="id.asc", limit=1)
            if rows:
                data["id"] = rows[0]["id"]
            self.db.upsert("quantrix_icp_configs", data)
            QMessageBox.information(self, "Saved", "ICP Config saved successfully.")
            self._refresh_icp_config()
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to save ICP Config:\n{e}")

    def _refresh_watchlist(self):
        posts = self.db.select(
            "instagram_posts",
            select="id,shortcode,post_url,posted_at,comments_count,scraped_at",
            order="scraped_at.desc"
        )
        self.watchlist_table.setRowCount(len(posts))
        for i, p in enumerate(posts):
            self.watchlist_table.setItem(i, 0, QTableWidgetItem(p.get("post_url", "")))
            self.watchlist_table.setItem(i, 1, QTableWidgetItem(p.get("shortcode", "")))
            self.watchlist_table.setItem(i, 2, QTableWidgetItem(
                p.get("posted_at", "")[:16].replace("T", " ") if p.get("posted_at") else ""))
            self.watchlist_table.setItem(i, 3, QTableWidgetItem(str(p.get("comments_count", 0))))

            view_btn = QPushButton("View Comments")
            view_btn.clicked.connect(lambda _, pid=p["id"]: self._view_post_comments(pid))
            self.watchlist_table.setCellWidget(i, 4, view_btn)

    def _view_post_comments(self, post_id: str):
        # Load this post's job and switch to results
        post = self.db.select_one("instagram_posts", f"id=eq.{post_id}")
        if post and post.get("job_id"):
            self._current_job_id = post["job_id"]
            self.tabs.setCurrentIndex(2)  # Switch to Results tab
            self._load_results(post["job_id"])

    def _load_results(self, job_id: str):
        self._loading_results = True
        try:
            self.results_job_combo.blockSignals(True)
            self.results_job_combo.clear()

            jobs = self.db.select(
                "instagram_scrape_jobs", select="id,post_url,status,posts_found,comments_found,replies_found,created_at",
                order="created_at.desc"
            )
            for j in jobs:
                short = str(j["id"])[:8]
                self.results_job_combo.addItem(f"{short} — {j['post_url'][:40]} — {j['status']}", j["id"])
                if str(j["id"]) == job_id:
                    self.results_job_combo.setCurrentIndex(self.results_job_combo.count() - 1)

            self.results_job_combo.blockSignals(False)
            self._loading_results = False
            # Auto-select first job if none selected and jobs exist
            if self.results_job_combo.currentIndex() < 0 and jobs:
                self.results_job_combo.setCurrentIndex(0)
                self._load_result_comments(jobs[0]["id"])
            elif job_id:
                self._load_result_comments(job_id)
        finally:
            self._loading_results = False

    def _on_result_job_changed(self):
        if getattr(self, "_loading_results", False):
            return
        job_id = self.results_job_combo.currentData()
        if job_id:
            self._load_result_comments(job_id)

    def _load_result_comments(self, job_id: str):
        if not job_id:
            self.stats_lbl.setText("Select a job from the Scrape tab.")
            self._clear_cards()
            return
        posts = self.db.select(
            "instagram_posts",
            eq=f"job_id=eq.{job_id}",
        )
        if not posts:
            self.stats_lbl.setText("No posts found.")
            self._clear_cards()
            return

        post = posts[0]
        comments = self.db.select(
            "instagram_post_comments",
            eq=f"post_id=eq.{post['id']}",
        )

        total_comments = sum(1 for c in comments if not c.get("is_reply"))
        total_replies = sum(1 for c in comments if c.get("is_reply"))
        self.stats_lbl.setText(
            f"Post: {post.get('post_url','')}  |  "
            f"Comments: {total_comments}  |  Replies: {total_replies}  |  "
            f"Total: {len(comments)}"
        )

        self._results_cache = [ScrapeThreadCommenter(c) for c in comments]
        self._apply_filter()

    def _apply_filter(self):
        btn_id = self.filter_group.checkedId()
        enriched_ids = {c.id for c in self._results_cache if c.is_enriched}

        filtered = self._results_cache
        if btn_id == 2:  # Enriched
            filtered = [c for c in self._results_cache if c.is_enriched]
        elif btn_id == 3:  # Unenriched
            filtered = [c for c in self._results_cache if not c.is_enriched]

        self._render_cards(filtered)

    def _render_cards(self, comments: list[ScrapeThreadCommenter]):
        # Clear existing cards
        while self.results_cards_lay.count():
            item = self.results_cards_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not comments:
            lbl = QLabel("No comments match this filter.")
            lbl.setStyleSheet("color: #3B82F6; padding: 20px;")
            self.results_cards_lay.addWidget(lbl)
            return

        for c in comments:
            card = QFrame()
            card.setFrameShape(QFrame.Shape.StyledPanel)
            card.setStyleSheet("""
                QFrame { background: #F7F7F7; border: 1px solid #E5E5E5; border-radius: 6px; padding: 10px; margin: 4px; }
                QLabel { color: #111111; }
            """)
            cl = QVBoxLayout(card)

            # Header
            hl = QHBoxLayout()
            hl.addWidget(QLabel(f"@{c.username}"))
            if c.is_reply:
                badge = QLabel("REPLY")
                badge.setStyleSheet("background: #F7F7F7; color: #3B82F6; padding: 2px 6px; border-radius: 4px; font-size: 10px; font-weight: bold; border: 1px solid #E5E5E5;")
                hl.addWidget(badge)
            if c.is_enriched:
                badge = QLabel("ENRICHED")
                badge.setStyleSheet("background: #3B82F6; color: #fff; padding: 2px 6px; border-radius: 4px; font-size: 10px; font-weight: bold;")
                hl.addWidget(badge)
            hl.addStretch()

            # Profile link
            if c.profile_url:
                link_lbl = QLabel(f'<a href="{c.profile_url}" style="color: #2563EB;">View Profile</a>')
                link_lbl.setOpenExternalLinks(True)
                hl.addWidget(link_lbl)

            cl.addLayout(hl)

            # Comment text
            if c.text:
                txt_lbl = QLabel(c.text[:300] + ("..." if len(c.text) > 300 else ""))
                txt_lbl.setWordWrap(True)
                cl.addWidget(txt_lbl)

            # Meta
            meta_lbl = QLabel(
                f"❤️ {c.likes}  |  {c.commented_at[:16] if c.commented_at else '?'}"
                + (f"  |  replying to @{c.parent_username}" if c.is_reply and c.parent_username else "")
            )
            meta_lbl.setStyleSheet("color: #3B82F6; font-size: 12px;")
            cl.addWidget(meta_lbl)

            # Enrich button
            if not c.is_enriched:
                enrich_btn = QPushButton("Enrich")
                enrich_btn.setStyleSheet(
                    "background: #3B82F6; color: #fff; font-weight: bold; "
                    "padding: 4px 12px; border-radius: 4px; "
                    "border: 1px solid transparent; "
                    "transition: all 0.2s ease;"
                )
                enrich_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                enrich_btn.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
                enrich_btn.enterEvent = lambda e: enrich_btn.setStyleSheet(
                    "background: #60A5FA; color: #fff; font-weight: bold; "
                    "padding: 4px 12px; border-radius: 4px; "
                    "border: 1px solid #3B82F6; "
                    "box-shadow: 0 0 12px 2px rgba(59, 130, 246, 0.4);"
                )
                enrich_btn.leaveEvent = lambda e: enrich_btn.setStyleSheet(
                    "background: #3B82F6; color: #fff; font-weight: bold; "
                    "padding: 4px 12px; border-radius: 4px; "
                    "border: 1px solid transparent;"
                )
                enrich_btn.clicked.connect(lambda _, cid=c.id: self._enrich_comment(cid))
                cl.addWidget(enrich_btn)

            self.results_cards_lay.addWidget(card)

        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        self.results_cards_lay.addWidget(spacer)

    def _clear_cards(self):
        while self.results_cards_lay.count():
            item = self.results_cards_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _load_leads(self):
        """Load enriched prospects that passed ICP filter into the Leads table."""
        try:
            prospects = self.db.select(
                "quantrix_prospects",
                eq="icp_status=eq.passed",
                order="updated_at.desc",
                limit=100,
            )

            self.leads_table.setRowCount(len(prospects))
            for i, p in enumerate(prospects):
                self.leads_table.setItem(i, 0, QTableWidgetItem(p.get("contact_name", "")))
                self.leads_table.setItem(
                    i, 1,
                    QTableWidgetItem(
                        "IG" if p.get("scrape_source") == "instagram_comments" else "LI"
                    ),
                )
                self.leads_table.setItem(i, 2, QTableWidgetItem(p.get("contact_email", "") or ""))
                self.leads_table.setItem(i, 3, QTableWidgetItem(p.get("phone", "") or ""))

                raw_data = p.get("raw_data", {}) or {}
                signals = raw_data.get("signals", [])
                signals_text = ", ".join(signals[:3]) if signals else ""
                self.leads_table.setItem(i, 4, QTableWidgetItem(signals_text))
                self.leads_table.setItem(i, 5, QTableWidgetItem(p.get("icp_status", "pending")))

            self.status_bar.showMessage(f"Loaded {len(prospects)} leads.")
        except Exception as e:
            log.warning("[LEADS] Failed to load: %s", e)
            self.status_bar.showMessage(f"Could not load leads: {e}")

    def _on_results_subtab_changed(self, index: int):
        if index == 1:  # Leads sub-tab
            self._load_leads()

    def _enrich_comment(self, comment_id: str):
        log.info("[USER] Enrich button clicked | comment_id=%s", comment_id[:8])
        _handler.flush()
        if getattr(self, "_enrich_worker", None) and self._enrich_worker.isRunning():
            return
        try:
            comment = self.db.select_one("instagram_post_comments", f"id=eq.{comment_id}")
            if not comment:
                return

            username = comment.get("commenter_username", "")
            profile_url = comment.get("commenter_profile_url", "")

            # Mark comment as enriched immediately to update UI
            self.db.update(
                "instagram_post_comments",
                {
                    "is_enriched": True,
                    "enriched_at": datetime.now(timezone.utc).isoformat(),
                },
                eq=f"id=eq.{comment_id}",
            )

            # Store for callbacks
            self._enrich_pending_username = username
            self._enrich_pending_profile_url = profile_url

            log.info("[ACTION] Starting enrichment pipeline for @%s", username)
            self.status_bar.showMessage(f"Starting enrichment for @{username}...")

            # Load ICP config from Supabase
            icp = self._load_icp_config()

            # Derive the correct profile URL based on platform; leave the other empty
            li_profile_url = ""
            ig_profile_url = ""
            platform = comment.get("platform", "instagram")
            if platform == "linkedin":
                username = comment.get("commenter_username", "")
                if username:
                    li_profile_url = f"https://linkedin.com/in/{username}"
            elif platform == "instagram":
                ig_profile_url = comment.get("commenter_profile_url", "")

            # Load cookies for this session
            cookies = None
            for combo in [self.session_combo, self.monitor_session_combo]:
                if combo.currentIndex() > 0:
                    sess_name = combo.currentText()
                    sessions = self.db.select("instagram_sessions", eq=f"name=eq.{sess_name}")
                    if sessions:
                        cookies = sessions[0].get("cookie_json")
                        log.info("[ENRICH] Using cookies from selected session: %s", sess_name)
                        break

            # Fallback: use most recently created session if no combo selection
            if not cookies:
                recent = self.db.select(
                    "instagram_sessions",
                    select="name,cookie_json",
                    order="created_at.desc",
                    limit=1,
                )
                if recent:
                    cookies = recent[0].get("cookie_json")
                    log.info("[ENRICH] No session selected — using most recent: %s", recent[0].get("name"))


            # Start enrichment worker
            self._enrich_worker = EnrichWorker(
                comment_id=comment_id,
                platform=platform,
                ig_profile_url=ig_profile_url,
                li_profile_url=li_profile_url,
                cookies=cookies,
                icp_config=icp,
                max_depth=3,
                vpn=self.vpn_enabled.isChecked() if hasattr(self, "vpn_enabled") else False,
            )
            self._enrich_worker.progress.connect(self._on_enrich_progress)
            self._enrich_worker.result_ready.connect(self._on_enrich_done)
            self._enrich_worker.error.connect(self._on_enrich_error)
            self._enrich_worker.start()

            # Refresh UI
            job_id = self._current_job_id
            if job_id:
                self._load_result_comments(job_id)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Enrich failed: {e}")

    def _on_enrich_progress(self, msg: str):
        self.status_bar.showMessage(msg)

    def _on_enrich_done(self, result: dict):
        username = getattr(self, "_enrich_pending_username", "")
        profile_url = getattr(self, "_enrich_pending_profile_url", "")
        self._enrich_pending_username = ""
        self._enrich_pending_profile_url = ""

        log.info(
            "[ENRICH] Done | comment_id=%s | passed=%s | contacts=%d",
            result.get("comment_id", "")[:8],
            result.get("filter_result", {}).get("passed"),
            len(result.get("contacts", [])),
        )

        try:
            filter_result = result.get("filter_result", {})
            icp_status = "passed" if filter_result.get("passed") else "rejected"
            signals = filter_result.get("signals", [])
            blockers = filter_result.get("blockers", [])

            self.db.upsert("quantrix_prospects", {
                "contact_name": username,
                "instagram_handle": username,
                "instagram_profile_url": profile_url,
                "linkedin_url": result.get("li_profile_url", ""),
                "raw_data": {
                    "nodes_found": result.get("nodes_found", 0),
                    "text_length": result.get("text_length", 0),
                    "signals": signals,
                    "blockers": blockers,
                    "filter_reasoning": filter_result.get("reasoning", ""),
                },
                "enrichment_sources": ["discovery_pipeline"],
                "last_enriched_at": datetime.now(timezone.utc).isoformat(),
                "scrape_source": "instagram_comments",
                "icp_status": icp_status,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            })

            # Write to enrichment_jobs table
            try:
                self.db.insert("enrichment_jobs", {
                    "comment_id": result.get("comment_id", ""),
                    "platform": result.get("platform", "instagram"),
                    "status": "passed" if filter_result.get("passed") else "failed",
                    "collected_text": result.get("collected_text", ""),
                    "filter_result": filter_result,
                    "contacts": result.get("contacts", []),
                    "nodes_found": result.get("nodes_found", 0),
                    "text_length": result.get("text_length", 0),
                })
            except Exception as e:
                log.warning("[ENRICH] Failed to write enrichment_jobs: %s", e)
        except Exception as e:
            log.warning("[ENRICH] Failed to upsert prospect: %s", e)

        self.status_bar.showMessage(
            f"Enrichment complete — {len(result.get('contacts', []))} contacts found."
        )

    def _on_enrich_error(self, err: str):
        log.error("[ENRICH] Error: %s", err)
        self.status_bar.showMessage(f"Enrichment failed: {err}")


# ── Auto-promote scraped profiles to unprocessed ─────────────────────────────

    def _promote_commenters_to_unprocessed(self, job_id: str, platform: str = "instagram"):
        """After scrape completes, upsert unique commenter profiles as unprocessed."""
        if not job_id:
            log.warning("[PROMOTE] No job_id — skipping")
            return
        try:
            posts = self.db.select("instagram_posts", eq=f"job_id=eq.{job_id}")
            if not posts:
                log.warning("[PROMOTE] No posts found for job %s — cannot promote", job_id[:8])
                return

            seen = set()
            count = 0
            failed = 0
            for post in posts:
                comments = self.db.select(
                    "instagram_post_comments",
                    eq=f"post_id=eq.{post['id']}",
                )
                for c in comments:
                    username = c.get("commenter_username", "")
                    profile_url = c.get("commenter_profile_url", "")
                    if not username or username in seen:
                        continue
                    seen.add(username)
                    try:
                        self.db.upsert("quantrix_prospects", {
                            "contact_name": username,
                            "instagram_handle": username,
                            "instagram_profile_url": profile_url,
                            "scrape_source": "instagram_comments",
                            "icp_status": "unprocessed",
                            "raw_data": {
                                "job_id": job_id,
                                "post_url": post.get("post_url", ""),
                            },
                        })
                        count += 1
                    except Exception as e:
                        failed += 1
                        log.warning("[PROMOTE] Upsert failed for @%s: %s", username, e)
            log.info("[PROMOTE] %d profiles → unprocessed (%d failed)", count, failed)
        except Exception as e:
            log.warning("[PROMOTE] Failed: %s", e)


# ═══════════════════════════════════════════════════════════════════════════════
    # NEW DESIGN SYSTEM UI — SP33D Rebuild
    # ═══════════════════════════════════════════════════════════════════════════════

    # ── Design tokens ─────────────────────────────────────────────────────────
    ACCENT = "#8B5CF6"
    ACCENT_HOVER = "#7C3AED"
    ACCENT_LIGHT = "#EDE9FE"
    BG = "#F5F5F7"
    BG_CARD = "#FFFFFF"
    SIDEBAR_BG = "#0F0F14"
    SIDEBAR_TEXT = "#A1A1AA"
    SIDEBAR_ACTIVE_BG = "#1F1F2E"
    TEXT = "#18181B"
    TEXT_MUTED = "#71717A"
    BORDER = "#E4E4E7"
    GREEN = "#10B981"
    RED = "#EF4444"
    YELLOW = "#F59E0B"

    SIDEBAR_ITEMS = [
        ("Home", "house"),
        ("Groups", "users"),
        ("Scraper", "plus-circle"),
        ("Leads", "target"),
        ("Enrichment", "zap"),
        ("ICP Filters", "sliders"),
        ("Exports", "download"),
        ("Integrations", "plug"),
        ("Settings", "settings"),
    ]

    def _build_new_ui(self):
        """Build the new sidebar + stacked-page UI. Called once from __init__."""
        from PySide6.QtGui import QFont, QFontDatabase

        # ── Load AllianceNo1 font ──────────────────────────────────────────────
        font_dir = Path(__file__).parent / "SP33D" / "fonts"
        for fname in ["AllianceNo1-Regular.woff", "AllianceNo1-Bold.woff"]:
            fpath = font_dir / fname
            if fpath.exists():
                QFontDatabase.addApplicationFont(str(fpath))

        FONT_FAMILY = "AllianceNo1"

        # ── Design system stylesheet ────────────────────────────────────────────
        self.setStyleSheet(f"""
            QMainWindow {{ background-color: {self.BG}; }}
            QWidget {{ background-color: {self.BG}; color: {self.TEXT};
                       font-family: '{FONT_FAMILY}', 'Segoe UI', sans-serif; font-size: 14px; }}
            QLabel {{ color: {self.TEXT}; background: transparent; }}
            QPushButton {{
                background-color: {self.ACCENT}; color: #fff;
                border: none; padding: 9px 20px;
                font-size: 14px; font-weight: bold; border-radius: 8px;
            }}
            QPushButton:hover {{ background-color: {self.ACCENT_HOVER}; }}
            QPushButton:pressed {{ background-color: #6D28D9; }}
            QPushButton:disabled {{ background-color: #D1D5DB; color: #9CA3AF; }}
            QLineEdit, QTextEdit {{
                background-color: #FAFAFA; color: {self.TEXT};
                border: 1.5px solid {self.BORDER}; padding: 8px 10px;
                font-size: 14px; border-radius: 8px;
            }}
            QLineEdit:focus, QTextEdit:focus {{
                border-color: {self.ACCENT};
                background-color: #FFF;
            }}
            QComboBox {{
                background-color: #FAFAFA; color: {self.TEXT};
                border: 1.5px solid {self.BORDER}; padding: 8px 10px;
                font-size: 14px; border-radius: 8px;
            }}
            QComboBox:focus {{ border-color: {self.ACCENT}; }}
            QComboBox::drop-down {{ border: none; width: 24px; }}
            QComboBox::down-arrow {{
                image: none; border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid {self.TEXT_MUTED};
                margin-right: 8px;
            }}
            QSpinBox {{
                background-color: #FAFAFA; color: {self.TEXT};
                border: 1.5px solid {self.BORDER}; padding: 6px 8px;
                font-size: 14px; border-radius: 8px;
            }}
            QSpinBox:focus {{ border-color: {self.ACCENT}; }}
            QSpinBox::up-button, QSpinBox::down-button {{
                background: transparent; border: none; width: 16px;
            }}
            QTabWidget::pane {{ border: none; background: transparent; }}
            QTabBar {{ background: transparent; }}
            QTabBar::tab {{
                background: transparent; color: {self.TEXT_MUTED};
                padding: 8px 16px; font-size: 14px; font-weight: 600;
                border: none; border-bottom: 2px solid transparent;
            }}
            QTabBar::tab:selected {{ color: {self.ACCENT}; border-bottom-color: {self.ACCENT}; }}
            QTabBar::tab:hover {{ color: {self.TEXT}; }}
            QTableWidget {{
                background-color: {self.BG_CARD}; color: {self.TEXT};
                gridline-color: {self.BORDER}; font-size: 13px;
                border: 1.5px solid {self.BORDER}; border-radius: 10px;
                outline: none;
            }}
            QTableWidget::item {{
                border-bottom: 1px solid {self.BORDER};
                padding: 8px 10px; color: {self.TEXT};
            }}
            QTableWidget::item:selected {{ background-color: {self.ACCENT_LIGHT}; color: {self.ACCENT}; }}
            QHeaderView::section {{
                background-color: {self.BG}; color: {self.TEXT_MUTED};
                padding: 10px 12px; font-size: 12px; font-weight: 700;
                text-transform: uppercase; letter-spacing: 0.5px;
                border: none; border-bottom: 1.5px solid {self.BORDER};
            }}
            QScrollBar:vertical {{ background: transparent; width: 6px; margin: 4px 0; }}
            QScrollBar::handle:vertical {{
                background: {self.BORDER}; border-radius: 3px; min-height: 40px;
            }}
            QScrollBar::handle:vertical:hover {{ background: {self.TEXT_MUTED}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
            QScrollBar:horizontal {{ background: transparent; height: 6px; margin: 4px 0; }}
            QScrollBar::handle:horizontal {{
                background: {self.BORDER}; border-radius: 3px; min-width: 40px;
            }}
            QScrollBar::handle:horizontal:hover {{ background: {self.TEXT_MUTED}; }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
            QStatusBar {{ background-color: {self.BG_CARD}; color: {self.TEXT_MUTED}; font-size: 12px;
                           border-top: 1px solid {self.BORDER}; }}
            QGroupBox {{
                border: 1.5px solid {self.BORDER}; border-radius: 10px;
                margin-top: 16px; font-size: 13px; font-weight: 700;
                color: {self.TEXT_MUTED}; padding: 12px;
                background: {self.BG_CARD};
            }}
            QGroupBox::title {{
                subcontrol-origin: margin; left: 12px; padding: 0 6px;
                color: {self.ACCENT};
            }}
            QCheckBox {{ color: {self.TEXT}; font-size: 14px; spacing: 8px; }}
            QCheckBox::indicator {{
                width: 18px; height: 18px; border: 2px solid {self.BORDER};
                border-radius: 5px; background-color: #FAFAFA;
            }}
            QCheckBox::indicator:checked {{ background-color: {self.ACCENT}; border-color: {self.ACCENT}; }}
            QRadioButton {{ color: {self.TEXT}; font-size: 14px; spacing: 8px; }}
            QRadioButton::indicator {{
                width: 18px; height: 18px; border: 2px solid {self.BORDER};
                border-radius: 9px; background-color: #FAFAFA;
            }}
            QRadioButton::indicator:checked {{ background-color: {self.ACCENT}; border-color: {self.ACCENT}; }}
            QFrame[frameShape="4"], QFrame[frameShape="5"] {{ color: {self.BORDER}; }}
            QListWidget {{
                background: {self.BG_CARD}; color: {self.TEXT}; border: 1.5px solid {self.BORDER};
                border-radius: 10px; font-size: 13px; padding: 4px;
            }}
            QListWidget::item {{
                padding: 8px 12px; border-radius: 6px; margin: 1px 2px;
            }}
            QListWidget::item:selected {{
                background: {self.ACCENT_LIGHT}; color: {self.ACCENT};
            }}
            QListWidget::item:hover {{ background: {self.BG}; }}
            QTextBrowser {{
                background: {self.BG_CARD}; color: {self.TEXT};
                border: 1.5px solid {self.BORDER}; border-radius: 10px;
                padding: 8px;
            }}
        """)

        # ── Sidebar + stacked layout ───────────────────────────────────────────
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Sidebar
        sidebar = QWidget()
        sidebar.setFixedWidth(220)
        sidebar.setStyleSheet(f"background: {self.SIDEBAR_BG};")
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)

        # Logo
        logo_area = QWidget()
        logo_area.setFixedHeight(64)
        logo_lay = QHBoxLayout(logo_area)
        logo_lay.setContentsMargins(16, 0, 16, 0)
        logo_lbl = QLabel("SP33D")
        logo_lbl.setStyleSheet(f"""
            color: {self.ACCENT}; font-size: 22px; font-weight: 900;
            letter-spacing: 2px;
        """)
        logo_lay.addWidget(logo_lbl)
        logo_lay.addStretch()
        sidebar_layout.addWidget(logo_area)

        # Divider
        div = QLabel()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: #1F1F2E;")
        sidebar_layout.addWidget(div)

        # Nav items
        self._nav_list = QListWidget()
        self._nav_list.setStyleSheet(f"""
            QListWidget {{
                background: {self.SIDEBAR_BG};
                border: none; padding: 8px 0;
                outline: none;
            }}
            QListWidget::item {{
                padding: 10px 16px; border-radius: 0; margin: 0;
                color: {self.SIDEBAR_TEXT}; font-size: 13px; font-weight: 600;
                border: none;
            }}
            QListWidget::item:selected {{
                background: {self.SIDEBAR_ACTIVE_BG};
                color: #FFFFFF;
                border-left: 3px solid {self.ACCENT};
                padding-left: 13px;
            }}
            QListWidget::item:hover:!selected {{
                background: {self.SIDEBAR_ACTIVE_BG};
                color: #FFFFFF;
            }}
        """)
        self._nav_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._nav_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for label, _ in self.SIDEBAR_ITEMS:
            self._nav_list.addItem(label)
        self._nav_list.setCurrentRow(0)
        self._nav_list.currentRowChanged.connect(self._on_sidebar_changed)
        sidebar_layout.addWidget(self._nav_list, 1)

        # Sidebar bottom
        bottom = QWidget()
        bottom.setFixedHeight(40)
        bottom_lay = QHBoxLayout(bottom)
        bottom_lay.setContentsMargins(16, 0, 16, 0)
        ver_lbl = QLabel("v1.0.0")
        ver_lbl.setStyleSheet(f"color: #3F3F46; font-size: 11px;")
        bottom_lay.addWidget(ver_lbl)
        bottom_lay.addStretch()
        sidebar_layout.addWidget(bottom)

        # Stacked pages
        self._pages = QStackedWidget()
        self._pages.setStyleSheet(f"background: {self.BG};")

        # Build all pages
        self._build_home_page()
        self._build_groups_page()
        self._build_scraper_page()
        self._build_leads_page()
        self._build_enrichment_page()
        self._build_icp_page()
        self._build_exports_page()
        self._build_integrations_page()
        self._build_settings_page()

        root.addWidget(sidebar)
        root.addWidget(self._pages, 1)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

    def _on_sidebar_changed(self, idx: int):
        """Switch to the selected page."""
        if 0 <= idx < self._pages.count():
            self._pages.setCurrentIndex(idx)
            name = self.SIDEBAR_ITEMS[idx][0]
            log.info("[USER] Page switched to: %s", name)
            # Refresh data on page entry
            if name == "Home":
                self._refresh_home_kpis()
            elif name == "Groups":
                self._refresh_groups_page()
            elif name == "Leads":
                self._refresh_leads_page()
            elif name == "Enrichment":
                self._refresh_enrichment_page()
            elif name == "Exports":
                self._refresh_watchlist()
            elif name == "ICP Filters":
                self._refresh_icp_config()

    # ── Home Page ───────────────────────────────────────────────────────────────

    def _kpi_card(self, title: str, value: str, subtitle: str = "") -> QWidget:
        """Reusable KPI card widget."""
        card = QWidget()
        card.setStyleSheet(f"""
            background: {self.BG_CARD}; border: 1.5px solid {self.BORDER};
            border-radius: 12px; padding: 16px;
        """)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(4)
        t = QLabel(title)
        t.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px; font-weight: 700;")
        v = QLabel(value)
        v.setStyleSheet(f"color: {self.TEXT}; font-size: 28px; font-weight: 900;")
        s = QLabel(subtitle)
        s.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 11px;")
        lay.addWidget(t)
        lay.addWidget(v)
        if subtitle:
            lay.addWidget(s)
        card._value_lbl = v  # store for later updates
        return card

    def _home_kpi_row(self) -> QWidget:
        """Top KPI row on home page."""
        row = QWidget()
        h = QHBoxLayout(row)
        h.setSpacing(12)

        def _fetch_count(table: str) -> str:
            try:
                rows = self.db.select(table, select="id")
                return str(len(rows)) if rows else "0"
            except Exception:
                return "—"

        groups = _fetch_count("scrape_groups")
        try:
            enriched = str(len(self.db.select("quantrix_prospects",
                eq="icp_status=eq.passed", select="id")))
        except Exception:
            enriched = "—"

        cards = [
            ("Groups", groups, "Active scrape groups"),
            ("Profiles", "—", "Collected across all sources"),
            ("Enriched", enriched, "Passed ICP filter"),
            ("Leads", enriched, "Ready for outreach"),
            ("Emails", "—", "Validated addresses"),
            ("Companies", "—", "Unique companies"),
        ]
        for title, value, subtitle in cards:
            h.addWidget(self._kpi_card(title, value, subtitle), 1)
        return row

    def _home_recent_groups_table(self) -> QWidget:
        """Recent groups table widget."""
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        h = QHBoxLayout()
        h.addWidget(QLabel("Recent Groups"))
        h.addStretch()
        see_all = QPushButton("View All")
        see_all.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {self.ACCENT};
                          font-size: 13px; padding: 4px 10px; }}
            QPushButton:hover {{ background: {self.ACCENT_LIGHT}; }}
        """)
        see_all.clicked.connect(lambda: self._nav_list.setCurrentRow(1))
        h.addWidget(see_all)
        lay.addLayout(h)

        self._home_groups_table = QTableWidget()
        self._home_groups_table.setColumnCount(4)
        self._home_groups_table.setHorizontalHeaderLabels(
            ["Name", "Platform", "Items", "Status"])
        self._home_groups_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._home_groups_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._home_groups_table.verticalHeader().setVisible(False)
        self._home_groups_table.setMaximumHeight(180)
        lay.addWidget(self._home_groups_table)
        return w

    def _home_activity_feed(self) -> QWidget:
        """Activity feed panel."""
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(QLabel("Recent Activity"))
        self._home_feed = QListWidget()
        self._home_feed.setMinimumHeight(160)
        self._home_feed.setStyleSheet("border: none; background: transparent;")
        lay.addWidget(self._home_feed)
        return w

    def _home_quick_actions(self) -> QWidget:
        """Quick action buttons."""
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(QLabel("Quick Actions"))

        actions = [
            ("➕ New Group", lambda: self._nav_list.setCurrentRow(2)),
            ("📊 View Leads", lambda: self._nav_list.setCurrentRow(3)),
            ("⚡ Run Enrichment", lambda: self._nav_list.setCurrentRow(4)),
            ("🔍 ICP Filters", lambda: self._nav_list.setCurrentRow(5)),
            ("📤 Export Data", lambda: self._nav_list.setCurrentRow(6)),
        ]
        for label, slot in actions:
            btn = QPushButton(label)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {self.BG_CARD}; color: {self.TEXT};
                    border: 1.5px solid {self.BORDER}; border-radius: 8px;
                    padding: 8px 12px; font-size: 13px; text-align: left;
                }}
                QPushButton:hover {{
                    border-color: {self.ACCENT}; color: {self.ACCENT};
                    background: {self.ACCENT_LIGHT};
                }}
            """)
            btn.clicked.connect(slot)
            lay.addWidget(btn)
        lay.addStretch()
        return w

    def _build_home_page(self):
        """Assemble the Home page."""
        page = QWidget()
        page.setStyleSheet(f"background: {self.BG};")
        root = QVBoxLayout(page)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(20)

        # Header
        header = QWidget()
        header.setFixedHeight(48)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(0, 0, 0, 0)
        greet = QLabel("Dashboard")
        greet.setStyleSheet(f"color: {self.TEXT}; font-size: 22px; font-weight: 900;")
        hl.addWidget(greet)
        hl.addStretch()
        # Refresh button
        ref_btn = QPushButton("↻ Refresh")
        ref_btn.setFixedWidth(100)
        ref_btn.clicked.connect(self._refresh_home_kpis)
        hl.addWidget(ref_btn)
        root.addWidget(header)

        # KPI row
        root.addWidget(self._home_kpi_row())

        # Bottom: groups table + feed + quick actions
        bottom = QWidget()
        bl = QHBoxLayout(bottom)
        bl.setSpacing(16)

        # Left: recent groups
        left = self._home_recent_groups_table()
        bl.addWidget(left, 2)

        # Right: activity + quick actions
        right_col = QVBoxLayout()
        right_col.setSpacing(16)
        right_col.addWidget(self._home_activity_feed(), 1)
        right_col.addWidget(self._home_quick_actions(), 1)

        right_w = QWidget()
        right_w.setLayout(right_col)
        bl.addWidget(right_w, 1)

        root.addWidget(bottom, 1)
        root.addStretch(0)
        self._pages.addWidget(page)

    def _refresh_home_kpis(self):
        """Reload KPI data on the home page."""
        self._home_groups_table.setRowCount(0)
        try:
            groups = self.db.select("scrape_groups", order="created_at.desc", limit=10)
            self._home_groups_table.setRowCount(len(groups))
            for i, g in enumerate(groups):
                self._home_groups_table.setItem(i, 0, QTableWidgetItem(g.get("name", "")))
                self._home_groups_table.setItem(i, 1, QTableWidgetItem(g.get("platform", "")))
                items = self.db.select("scrape_group_items",
                    eq=f"group_id=eq.{g.get('id')}", select="id")
                self._home_groups_table.setItem(i, 2, QTableWidgetItem(str(len(items) if items else 0)))
                self._home_groups_table.setItem(i, 3, QTableWidgetItem(
                    "Active" if g.get("status") == "active" else "Idle"))
        except Exception as e:
            log.warning("[HOME] Failed to load groups: %s", e)

        # Activity feed
        self._home_feed.clear()
        try:
            jobs = self.db.select("scrape_jobs", order="created_at.desc", limit=8) or []
            for job in jobs:
                platform = job.get("platform", "?")
                status = job.get("status", "?")
                icon = "✅" if status == "completed" else "⏳" if status == "running" else "❌"
                self._home_feed.addItem(f"{icon} {platform.upper()} scrape — {status} · {job.get('created_at','')[:16]}")
        except Exception:
            self._home_feed.addItem("No recent activity")

    # ── Groups Page ────────────────────────────────────────────────────────────

    # ══════════════════════════════════════════════════════════════════════════════
    # GROUPS PAGE
    # ══════════════════════════════════════════════════════════════════════════════

    PLATFORM_COLORS = {
        "instagram": "#E1306C",
        "linkedin":   "#0A66C2",
        "reddit":     "#FF4500",
        "twitter":    "#1DA1F2",
        "facebook":   "#1877F2",
    }
    PLATFORM_INITIALS = {
        "instagram": "IG",
        "linkedin":   "LI",
        "reddit":     "RD",
        "twitter":    "TW",
        "facebook":   "FB",
    }

    def _build_groups_page(self):
        """Groups page matching the reference design exactly."""
        page = QWidget()
        page.setStyleSheet(f"background: {self.BG};")
        root = QVBoxLayout(page)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(14)

        # ── Page header ─────────────────────────────────────────────────────────
        header = QWidget()
        header.setFixedHeight(40)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(0, 0, 0, 0)
        title_lbl = QLabel("Groups")
        title_lbl.setStyleSheet(f"color: #3F3F46; font-size: 16px; font-weight: 800;")
        hl.addWidget(title_lbl)
        hl.addStretch()
        create_btn = QPushButton("+ Create")
        create_btn.setFixedSize(90, 32)
        create_btn.setStyleSheet(f"""
            QPushButton {{
                background: {self.ACCENT}; color: #fff;
                border-radius: 16px; font-size: 13px; font-weight: 700;
                padding: 0;
            }}
            QPushButton:hover {{ background: {self.ACCENT_HOVER}; }}
        """)
        create_btn.clicked.connect(lambda: self._nav_list.setCurrentRow(2))
        hl.addWidget(create_btn)
        root.addWidget(header)

        # ── Search + filter bar ────────────────────────────────────────────────
        toolbar = QWidget()
        toolbar.setFixedHeight(52)
        tl = QHBoxLayout(toolbar)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(10)

        # Search bar with magnifying glass icon
        search_container = QWidget()
        search_container.setFixedHeight(36)
        search_lay = QHBoxLayout(search_container)
        search_lay.setContentsMargins(10, 0, 10, 0)
        search_lay.setSpacing(6)
        search_lay.setStretch(1, 1)
        search_icon_lbl = QLabel("🔍")
        search_icon_lbl.setFixedWidth(20)
        search_icon_lbl.setStyleSheet("background: transparent; color: #A1A1AA; font-size: 13px;")
        self._groups_search = QLineEdit()
        self._groups_search.setPlaceholderText("Search groups...")
        self._groups_search.setFixedHeight(36)
        self._groups_search.setStyleSheet(f"""
            QLineEdit {{
                background: #FFFFFF; color: {self.TEXT}; border: 1.5px solid {self.BORDER};
                border-radius: 18px; padding: 0 12px; font-size: 13px;
            }}
            QLineEdit:focus {{ border-color: {self.ACCENT}; background: #FFF; }}
        """)
        self._groups_search.textChanged.connect(self._on_groups_search_changed)
        search_lay.addWidget(search_icon_lbl)
        search_lay.addWidget(self._groups_search)
        tl.addWidget(search_container, 1)

        # Tab pills: All | Post | Profile
        tabs_w = QWidget()
        tabs_l = QHBoxLayout(tabs_w)
        tabs_l.setContentsMargins(0, 0, 0, 0)
        tabs_l.setSpacing(6)
        self._group_filter_tabs = []
        for label in ["All", "Post", "Profile"]:
            btn = QPushButton(label)
            btn.setFixedHeight(32)
            btn.setCheckable(True)
            btn.setChecked(label == "All")
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: #FFFFFF; color: #71717A; border: 1.5px solid {self.BORDER};
                    border-radius: 16px; font-size: 12px; font-weight: 600;
                    padding: 0 14px;
                }}
                QPushButton:checked {{
                    background: #FFFFFF; color: {self.TEXT}; border-color: {self.BORDER};
                    font-weight: 700;
                }}
            """)
            btn.clicked.connect(
                lambda _, lbl=label, b=btn: self._on_group_filter_tab(lbl, b))
            self._group_filter_tabs.append((label, btn))
            tabs_l.addWidget(btn)
        tl.addWidget(tabs_w)

        # Sort dropdown
        self._groups_sort_combo = QComboBox()
        self._groups_sort_combo.setFixedHeight(32)
        self._groups_sort_combo.addItems(["Newest", "Oldest", "Name A-Z", "Most Items"])
        self._groups_sort_combo.setStyleSheet(f"""
            QComboBox {{
                background: #FFFFFF; color: {self.TEXT}; border: 1.5px solid {self.BORDER};
                border-radius: 16px; padding: 0 12px; font-size: 12px; font-weight: 600;
                min-width: 90px;
            }}
        """)
        self._groups_sort_combo.currentIndexChanged.connect(self._refresh_groups_list)
        tl.addWidget(self._groups_sort_combo)
        root.addWidget(toolbar)

        # ── Two-column body ────────────────────────────────────────────────────
        body = QWidget()
        bl = QHBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(14)

        # Left: groups list
        self._groups_list_widget = QListWidget()
        self._groups_list_widget.setStyleSheet(f"""
            QListWidget {{
                background: {self.BG}; border: none; outline: none;
                padding: 6px;
            }}
            QListWidget::item {{
                background: transparent; border-radius: 10px;
                padding: 10px; margin-bottom: 4px;
            }}
            QListWidget::item:selected {{ background: transparent; }}
        """)
        self._groups_list_widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._groups_list_widget.setSpacing(4)
        self._groups_list_widget.itemClicked.connect(self._on_group_row_clicked)
        bl.addWidget(self._groups_list_widget, 1)

        # Right: detail panel
        self._group_detail_w = QWidget()
        self._group_detail_w.setFixedWidth(340)
        dl = QVBoxLayout(self._group_detail_w)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(14)

        # Selected group name heading
        self._group_detail_name = QLabel("Select a group")
        self._group_detail_name.setStyleSheet(f"color: {self.TEXT}; font-size: 20px; font-weight: 900;")
        dl.addWidget(self._group_detail_name)

        # KPI stat cards
        kpi_row = QWidget()
        kri = QHBoxLayout(kpi_row)
        kri.setContentsMargins(0, 0, 0, 0)
        kri.setSpacing(10)
        self._kpi_posts_val = QLabel("0")
        self._kpi_comments_val = QLabel("0")
        self._kpi_enriched_val = QLabel("0")
        for val_lbl, label_text in [
            (self._kpi_posts_val, "Posts scraped"),
            (self._kpi_comments_val, "Comments scraped"),
            (self._kpi_enriched_val, "Enriched"),
        ]:
            box = QWidget()
            box.setStyleSheet(f"""
                background: #FFFFFF; border: 1.5px solid {self.BORDER};
                border-radius: 10px; padding: 10px;
            """)
            b = QVBoxLayout(box)
            b.setContentsMargins(8, 6, 8, 6)
            b.setSpacing(2)
            val_lbl.setStyleSheet(f"color: {self.ACCENT}; font-size: 22px; font-weight: 900;")
            lbl = QLabel(label_text)
            lbl.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 11px; font-weight: 600;")
            b.addWidget(val_lbl)
            b.addWidget(lbl)
            kri.addWidget(box)
        dl.addWidget(kpi_row)

        # Details card (Group Name + Type inputs)
        details_card = QWidget()
        details_card.setStyleSheet(f"""
            background: #FFFFFF; border: 1.5px solid {self.BORDER};
            border-radius: 10px; padding: 12px;
        """)
        dtl = QFormLayout(details_card)
        dtl.setContentsMargins(0, 0, 0, 0)
        dtl.setSpacing(10)
        dtl.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self._detail_name_input = QLineEdit()
        self._detail_name_input.setFixedHeight(32)
        self._detail_name_input.setStyleSheet(f"""
            QLineEdit {{
                background: {self.BG}; color: {self.TEXT};
                border: 1.5px solid {self.BORDER};
                border-radius: 8px; padding: 0 10px; font-size: 13px; font-weight: 600;
            }}
            QLineEdit:focus {{ border-color: {self.ACCENT}; }}
        """)
        self._detail_type_combo = QComboBox()
        self._detail_type_combo.setFixedHeight(32)
        self._detail_type_combo.addItems(["post", "id"])
        self._detail_type_combo.setStyleSheet(f"""
            QComboBox {{
                background: {self.BG}; color: {self.TEXT};
                border: 1.5px solid {self.BORDER};
                border-radius: 8px; padding: 0 10px; font-size: 13px; font-weight: 600;
            }}
        """)
        dtl.addRow("Group Name", self._detail_name_input)
        dtl.addRow("Group Type", self._detail_type_combo)
        dl.addWidget(details_card)

        # Inputs section
        inp_card = QWidget()
        inp_card.setStyleSheet(f"""
            background: #FFFFFF; border: 1.5px solid {self.BORDER};
            border-radius: 10px; padding: 12px;
        """)
        il = QVBoxLayout(inp_card)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(8)
        inp_hdr = QHBoxLayout()
        inp_hdr.setSpacing(6)
        inp_title = QLabel("Inputs")
        inp_title.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 11px; font-weight: 700;")
        self._inp_count_lbl = QLabel("(0)")
        self._inp_count_lbl.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 11px; font-weight: 700;")
        inp_hdr.addWidget(inp_title)
        inp_hdr.addWidget(self._inp_count_lbl)
        inp_hdr.addStretch()
        il.addLayout(inp_hdr)
        self._inp_list = QListWidget()
        self._inp_list.setFixedHeight(120)
        self._inp_list.setStyleSheet(f"""
            QListWidget {{
                background: {self.BG}; color: {self.TEXT}; border: none;
                border-radius: 8px; font-size: 12px; padding: 4px;
            }}
            QListWidget::item {{
                padding: 5px 6px; border-radius: 5px; margin: 1px 0;
            }}
        """)
        il.addWidget(self._inp_list)
        add_inp_row = QHBoxLayout()
        add_inp_row.setSpacing(6)
        self._add_inp_input = QLineEdit()
        self._add_inp_input.setFixedHeight(30)
        self._add_inp_input.setPlaceholderText("Paste URL or ID...")
        self._add_inp_input.setStyleSheet(f"""
            QLineEdit {{
                background: {self.BG}; color: {self.TEXT};
                border: 1.5px solid {self.BORDER};
                border-radius: 8px; padding: 0 8px; font-size: 12px;
            }}
            QLineEdit:focus {{ border-color: {self.ACCENT}; }}
        """)
        add_btn = QPushButton("Add")
        add_btn.setFixedSize(50, 30)
        add_btn.setStyleSheet(f"""
            QPushButton {{
                background: {self.BG}; color: {self.TEXT};
                border: 1.5px solid {self.BORDER};
                border-radius: 8px; font-size: 12px; font-weight: 700;
            }}
            QPushButton:hover {{ border-color: {self.ACCENT}; color: {self.ACCENT}; }}
        """)
        add_btn.clicked.connect(self._add_group_input)
        self._add_inp_input.returnPressed.connect(self._add_group_input)
        add_inp_row.addWidget(self._add_inp_input, 1)
        add_inp_row.addWidget(add_btn)
        il.addLayout(add_inp_row)
        dl.addWidget(inp_card)

        dl.addStretch()

        # Action buttons
        self._scrape_selected_btn = QPushButton("Scrape")
        self._scrape_selected_btn.setFixedHeight(40)
        self._scrape_selected_btn.setStyleSheet(f"""
            QPushButton {{
                background: {self.GREEN}; color: #fff;
                border-radius: 10px; font-size: 14px; font-weight: 800;
            }}
            QPushButton:hover {{ background: #059669; }}
        """)
        self._scrape_selected_btn.clicked.connect(self._scrape_selected_group)
        dl.addWidget(self._scrape_selected_btn)

        self._delete_selected_btn = QPushButton("Delete Group")
        self._delete_selected_btn.setFixedHeight(36)
        self._delete_selected_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {self.RED};
                border: 1.5px solid {self.RED};
                border-radius: 8px; font-size: 13px; font-weight: 700;
            }}
            QPushButton:hover {{
                background: {self.RED}; color: #fff;
            }}
        """)
        self._delete_selected_btn.clicked.connect(self._delete_selected_group)
        dl.addWidget(self._delete_selected_btn)

        bl.addWidget(self._group_detail_w)
        root.addWidget(body, 1)
        self._pages.addWidget(page)

        # Internal state
        self._selected_group_id: Optional[str] = None
        self._groups_all: list[dict] = []

    def _on_group_filter_tab(self, label: str, btn: QPushButton):
        """Handle All/Post/Profile tab click."""
        for lbl, b in self._group_filter_tabs:
            b.setChecked(lbl == label and b == btn)
        self._refresh_groups_list()

    def _on_groups_search_changed(self, text: str):
        self._refresh_groups_list()

    def _refresh_groups_list(self):
        """Build/rebuild the groups list widget based on filter + search."""
        self._groups_list_widget.clear()
        search = self._groups_search.text().lower()
        sort = self._groups_sort_combo.currentText()
        filter_tab = next((lbl for lbl, _ in self._group_filter_tabs if _.isChecked()), "All")

        try:
            all_groups = self.db.select("scrape_groups", order="created_at.desc")
        except Exception as e:
            log.warning("[GROUPS] Load failed: %s", e)
            return

        groups = []
        for g in (all_groups or []):
            name = g.get("name", "")
            gtype = g.get("group_type", "")
            if search and search not in name.lower():
                continue
            if filter_tab == "Post" and gtype != "post":
                continue
            if filter_tab == "Profile" and gtype != "id":
                continue
            groups.append(g)

        if sort == "Oldest":
            groups.reverse()
        elif sort == "Name A-Z":
            groups.sort(key=lambda g: g.get("name", ""))
        elif sort == "Most Items":
            def item_count(g):
                try:
                    items = self.db.select("scrape_group_items",
                        eq=f"group_id=eq.{g['id']}", select="id")
                    return len(items) if items else 0
                except Exception:
                    return 0
            groups.sort(key=item_count, reverse=True)

        self._groups_all = groups
        for g in groups:
            self._groups_list_widget.addItem(self._make_group_item(g))

    def _make_group_item(self, g: dict) -> QListWidgetItem:
        """Build a custom-styled list item for a group row."""
        name = g.get("name", "")
        platform = g.get("platform", "instagram")
        gtype = g.get("group_type", "post")
        status = g.get("status", "idle")
        initial = self.PLATFORM_INITIALS.get(platform, "??")
        dot_color = self.GREEN if status == "active" else "#D1D5DB"
        border_color = self.ACCENT if g.get("id") == self._selected_group_id else "transparent"
        bg_color = "#FFFFFF" if g.get("id") == self._selected_group_id else "transparent"

        # Count items
        try:
            items = self.db.select("scrape_group_items",
                eq=f"group_id=eq.{g['id']}", select="id")
            item_count = len(items) if items else 0
        except Exception:
            item_count = 0

        plat_color = self.PLATFORM_COLORS.get(platform, self.ACCENT)

        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, g.get("id"))
        item.setText(f"  {name}||{platform}||{gtype}||{status}||{initial}||{dot_color}||{item_count}||{border_color}||{bg_color}||{plat_color}")
        return item

    def _groups_list_item_widget(self, g: dict) -> QWidget:
        """Build the custom widget for a group list row."""
        name = g.get("name", "")
        platform = g.get("platform", "instagram")
        gtype = g.get("group_type", "post")
        status = g.get("status", "idle")
        initial = self.PLATFORM_INITIALS.get(platform, "??")
        dot_color = self.GREEN if status == "active" else "#D1D5DB"
        is_selected = g.get("id") == self._selected_group_id
        plat_color = self.PLATFORM_COLORS.get(platform, self.ACCENT)

        try:
            items = self.db.select("scrape_group_items",
                eq=f"group_id=eq.{g['id']}", select="id")
            item_count = len(items) if items else 0
        except Exception:
            item_count = 0

        row = QWidget()
        row.setStyleSheet(f"""
            background: {'#FFFFFF' if is_selected else 'transparent'};
            border: {'2px solid ' + self.ACCENT if is_selected else '1.5px solid transparent'};
            border-radius: 10px;
            padding: 10px;
        """ if is_selected else f"""
            background: transparent;
            border-radius: 10px;
            padding: 10px;
        """)
        rl = QHBoxLayout(row)
        rl.setContentsMargins(10, 8, 10, 8)
        rl.setSpacing(10)

        # Platform icon (purple circle with initial)
        icon_lbl = QLabel(initial)
        icon_lbl.setFixedSize(32, 32)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setStyleSheet(f"""
            background: {plat_color};
            color: #FFFFFF;
            border-radius: 16px;
            font-size: 10px;
            font-weight: 900;
        """)
        rl.addWidget(icon_lbl)

        # Name + platform label
        txt = QWidget()
        tl = QVBoxLayout(txt)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(2)
        name_lbl = QLabel(name)
        name_lbl.setStyleSheet(f"color: {self.TEXT}; font-size: 13px; font-weight: 700;")
        plat_lbl = QLabel(f"{platform.title()} · {gtype} · {item_count} items")
        plat_lbl.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 11px;")
        tl.addWidget(name_lbl)
        tl.addWidget(plat_lbl)
        rl.addWidget(txt, 1)

        # Status dot
        dot = QLabel()
        dot.setFixedSize(8, 8)
        dot.setStyleSheet(f"background: {dot_color}; border-radius: 4px;")
        rl.addWidget(dot)

        return row

    def _on_group_row_clicked(self, item: QListWidgetItem):
        """Load group detail when a row is clicked."""
        group_id = item.data(Qt.ItemDataRole.UserRole)
        if not group_id:
            return
        self._selected_group_id = group_id
        # Find the group data
        g = next((x for x in self._groups_all if x.get("id") == group_id), None)
        if not g:
            return

        name = g.get("name", "")
        platform = g.get("platform", "instagram")
        gtype = g.get("group_type", "post")

        # Update heading
        self._group_detail_name.setText(name)

        # Update details inputs
        self._detail_name_input.setText(name)
        self._detail_type_combo.blockSignals(True)
        self._detail_type_combo.setCurrentText(gtype)
        self._detail_type_combo.blockSignals(False)

        # Count items and set KPIs
        try:
            items = self.db.select("scrape_group_items",
                eq=f"group_id=eq.{group_id}", select="*")
            item_count = len(items) if items else 0
            self._inp_count_lbl.setText(f"({item_count})")
        except Exception:
            item_count = 0
            self._inp_count_lbl.setText("(0)")

        # Estimate posts and comments from items (rough)
        self._kpi_posts_val.setText(str(item_count))
        self._kpi_comments_val.setText("—")
        self._kpi_enriched_val.setText("—")

        # Reload inputs list
        self._inp_list.clear()
        try:
            group_items = self.db.select("scrape_group_items",
                eq=f"group_id=eq.{group_id}", select="item_value")
            for gi in (group_items or []):
                self._inp_list.addItem(gi.get("item_value", ""))
        except Exception:
            pass

        # Re-render the list with selection highlight
        self._refresh_groups_list()

    def _refresh_groups_page(self):
        """Called when entering the Groups page."""
        self._refresh_groups_list()

    def _add_group_input(self):
        """Add an input item to the selected group."""
        if not self._selected_group_id:
            QMessageBox.information(self, "Select a group", "Select a group first.")
            return
        val = self._add_inp_input.text().strip()
        if not val:
            return
        try:
            gtype = self._detail_type_combo.currentText()
            self.db.insert("scrape_group_items", {
                "group_id": self._selected_group_id,
                "item_value": val,
                "item_type": gtype,
            })
            self._add_inp_input.clear()
            self._on_group_row_clicked(
                self._groups_list_widget.currentItem() or QListWidgetItem())
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to add input: {e}")

    def _scrape_selected_group(self):
        """Scrape the currently selected group."""
        if not self._selected_group_id:
            return
        g = next((x for x in self._groups_all if x.get("id") == self._selected_group_id), None)
        if not g:
            return
        self._scrape_group(self._selected_group_id, g.get("platform", "instagram"),
                           g.get("group_type", "post"), None)
        self.status_bar.showMessage(f"Scraping group '{g.get('name', '')}'...", 3000)

    def _delete_selected_group(self):
        """Delete the currently selected group."""
        if not self._selected_group_id:
            return
        g = next((x for x in self._groups_all if x.get("id") == self._selected_group_id), None)
        name = g.get("name", "") if g else ""
        reply = QMessageBox.question(
            self, "Delete Group",
            f"Delete group '{name}' and all its items?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        try:
            self.db.delete("scrape_groups", f"id=eq.{self._selected_group_id}")
            self._selected_group_id = None
            self._group_detail_name.setText("Select a group")
            self._detail_name_input.clear()
            self._inp_list.clear()
            self._inp_count_lbl.setText("(0)")
            self._kpi_posts_val.setText("0")
            self._kpi_comments_val.setText("0")
            self._kpi_enriched_val.setText("0")
            self._refresh_groups_list()
            self.status_bar.showMessage(f"Group '{name}' deleted", 3000)
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Delete failed: {e}")

    def _quick_create_group(self):
        name = self._quick_group_name.text().strip()
        if not name:
            QMessageBox.warning(self, "Error", "Group name cannot be empty.")
            return
        platform = self._quick_platform_combo.currentText()
        gtype = self._quick_type_combo.currentText()
        try:
            self.db.insert("scrape_groups", {"name": name, "platform": platform, "group_type": gtype})
            self._quick_group_name.clear()
            self._refresh_groups_list()
            self.status_bar.showMessage(f"Group '{name}' created", 3000)
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to create group: {e}")

    # ── Scraper Page — Create New Group ─────────────────────────────────────────

    def _build_scraper_page(self):
        """Create New Scrape Group — sectioned, guided-flow Scraper page."""
        page = QWidget()
        page.setStyleSheet(f"background: {self.BG};")
        root = QHBoxLayout(page)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(20)

        # ── LEFT: scrollable step-by-step form ─────────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setStyleSheet(f"""
            QScrollArea {{ background: transparent; border: none; }}
            QScrollBar:vertical {{ background: transparent; width: 6px; margin: 4px 0; }}
            QScrollBar::handle:vertical {{ background: {self.BORDER}; border-radius: 3px; min-height: 40px; }}
            QScrollBar::handle:vertical:hover {{ background: {self.TEXT_MUTED}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
        root.addWidget(scroll, 1)

        form = QWidget()
        fl = QVBoxLayout(form)
        fl.setContentsMargins(0, 0, 16, 0)
        fl.setSpacing(28)

        # ── Page Header ────────────────────────────────────────────────────────
        hdr = QLabel("Create New Scrape Group")
        hdr.setStyleSheet(f"color: {self.TEXT}; font-size: 22px; font-weight: 900;")
        fl.addWidget(hdr)
        hdr_sub = QLabel("Group multiple posts and/or IDs together. We'll scrape, enrich and find leads from all of them.")
        hdr_sub.setWordWrap(True)
        hdr_sub.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 13px; line-height: 1.5;")
        fl.addWidget(hdr_sub)
        fl.addSpacing(6)

        # Helper: section header
        def section_header(step_num: str, title: str, subtitle: str) -> QWidget:
            w = QWidget()
            l = QHBoxLayout(w)
            l.setContentsMargins(0, 0, 0, 0)
            l.setSpacing(10)
            num = QLabel(step_num)
            num.setFixedSize(28, 28)
            num.setAlignment(Qt.AlignmentFlag.AlignCenter)
            num.setStyleSheet(f"background: {self.ACCENT}; color: #fff; border-radius: 14px; font-size: 13px; font-weight: 900;")
            l.addWidget(num)
            txt = QWidget()
            tl = QVBoxLayout(txt)
            tl.setContentsMargins(0, 0, 0, 0)
            tl.setSpacing(1)
            t = QLabel(title)
            t.setStyleSheet(f"color: {self.TEXT}; font-size: 15px; font-weight: 800;")
            tl.addWidget(t)
            s = QLabel(subtitle)
            s.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px;")
            tl.addWidget(s)
            l.addWidget(txt, 1)
            return w

        # Helper: card
        def card() -> QWidget:
            w = QWidget()
            w.setStyleSheet(f"background: {self.BG_CARD}; border: 1.5px solid {self.BORDER}; border-radius: 12px;")
            return w

        # Helper: pill button
        def pill_btn(text: str, checked: bool = False) -> QPushButton:
            b = QPushButton(text)
            b.setCheckable(True)
            b.setFixedHeight(34)
            b.setStyleSheet(f"""
                QPushButton {{
                    background: {'transparent' if not checked else self.ACCENT};
                    color: {'#fff' if checked else self.TEXT};
                    border: 1.5px solid {'transparent' if checked else self.BORDER};
                    border-radius: 8px; font-size: 13px; font-weight: 700; padding: 0 14px;
                }}
                QPushButton:hover {{ border-color: {self.ACCENT}; color: {self.ACCENT}; }}
                QPushButton:checked {{ background: {self.ACCENT}; color: #fff; border-color: {self.ACCENT}; }}
            """)
            if checked:
                b.setChecked(True)
            return b

        # Helper: dropdown
        def make_dropdown(items: list, width: int = 200) -> QComboBox:
            cb = QComboBox()
            cb.addItems(items)
            cb.setFixedHeight(36)
            cb.setFixedWidth(width)
            cb.setStyleSheet(f"""
                QComboBox {{
                    background: #fff; color: {self.TEXT};
                    border: 1.5px solid {self.BORDER}; border-radius: 8px;
                    padding: 0 12px; font-size: 13px;
                }}
                QComboBox:focus {{ border-color: {self.ACCENT}; }}
                QComboBox::dropDown {{ border: none; width: 28px; }}
                QComboBox::downArrow {{ image: none; border-left: 5px solid transparent; border-right: 5px solid transparent; border-top: 5px solid {self.TEXT_MUTED}; }}
            """)
            return cb

        # Helper: labeled field
        def labeled_field(label: str, widget: QWidget) -> QWidget:
            w = QWidget()
            l = QVBoxLayout(w)
            l.setContentsMargins(0, 0, 0, 0)
            l.setSpacing(5)
            lb = QLabel(label)
            lb.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px; font-weight: 600;")
            l.addWidget(lb)
            l.addWidget(widget)
            return w

        # ─────────────────────────────────────────────────────────────────────
        # SECTION 1 — NAME YOUR GROUP
        # ─────────────────────────────────────────────────────────────────────
        fl.addWidget(section_header(
            "1", "Name Your Group",
            "Give your group a name so you can easily find and manage it later."))

        s1_card = card()
        s1 = QHBoxLayout(s1_card)
        s1.setContentsMargins(16, 14, 16, 14)
        s1.setSpacing(12)
        self._scraper_group_name = QLineEdit()
        self._scraper_group_name.setPlaceholderText("e.g. SaaS Founders – May Campaign")
        self._scraper_group_name.setFixedHeight(38)
        self._scraper_group_name.setStyleSheet(f"""
            QLineEdit {{
                background: #fff; color: {self.TEXT}; border: 1.5px solid {self.BORDER};
                border-radius: 8px; padding: 0 12px; font-size: 13px;
            }}
            QLineEdit:focus {{ border-color: {self.ACCENT}; }}
        """)
        s1.addWidget(self._scraper_group_name, 1)
        self._scraper_name_counter = QLabel("0/80")
        self._scraper_name_counter.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px; min-width: 40px;")
        s1.addWidget(self._scraper_name_counter)
        fl.addWidget(s1_card)

        # ─────────────────────────────────────────────────────────────────────
        # SECTION 2 — ADD INPUTS
        # ─────────────────────────────────────────────────────────────────────
        fl.addWidget(section_header(
            "2", "Add Inputs",
            "Add post URLs and/or profile IDs. You can mix both in the same group."))

        s2_card = card()
        s2_card_l = QHBoxLayout(s2_card)
        s2_card_l.setContentsMargins(16, 14, 16, 14)
        s2_card_l.setSpacing(16)

        # Left: input tabs + area
        left_inp = QWidget()
        li_l = QVBoxLayout(left_inp)
        li_l.setContentsMargins(0, 0, 0, 0)
        li_l.setSpacing(10)

        # Tab bar
        self._scraper_input_tabs = QTabWidget()
        self._scraper_input_tabs.setTabPosition(QTabWidget.TabPosition.North)
        self._scraper_input_tabs.setStyleSheet(f"""
            QTabWidget {{ background: transparent; border: none; }}
            QTabBar {{
                background: transparent; border: none;
            }}
            QTabBar::tab {{
                background: #F4F4F5; color: {self.TEXT_MUTED};
                padding: 7px 16px; font-size: 13px; border-radius: 8px;
                border: none; margin-right: 6px; font-weight: 600;
            }}
            QTabBar::tab:selected {{
                background: {self.ACCENT}; color: #fff;
            }}
        """)

        # Posts / URLs tab
        posts_w = QWidget()
        pl = QVBoxLayout(posts_w)
        pl.setContentsMargins(0, 8, 0, 0)
        pl.setSpacing(8)
        self._scraper_posts_edit = QTextEdit()
        self._scraper_posts_edit.setPlaceholderText("Paste post URLs (one per line)")
        self._scraper_posts_edit.setMinimumHeight(100)
        self._scraper_posts_edit.setStyleSheet(f"""
            QTextEdit {{
                background: #fff; color: {self.TEXT}; border: 1.5px solid {self.BORDER};
                border-radius: 8px; padding: 10px 12px; font-size: 13px;
            }}
            QTextEdit:focus {{ border-color: {self.ACCENT}; }}
        """)
        pl.addWidget(self._scraper_posts_edit)
        self._scraper_input_tabs.addTab(posts_w, "Posts / URLs")

        # Profile IDs tab
        profiles_w = QWidget()
        prl = QVBoxLayout(profiles_w)
        prl.setContentsMargins(0, 8, 0, 0)
        prl.setSpacing(8)
        self._scraper_profiles_edit = QTextEdit()
        self._scraper_profiles_edit.setPlaceholderText("Paste profile IDs (one per line)")
        self._scraper_profiles_edit.setMinimumHeight(100)
        self._scraper_profiles_edit.setStyleSheet(f"""
            QTextEdit {{
                background: #fff; color: {self.TEXT}; border: 1.5px solid {self.BORDER};
                border-radius: 8px; padding: 10px 12px; font-size: 13px;
            }}
            QTextEdit:focus {{ border-color: {self.ACCENT}; }}
        """)
        prl.addWidget(self._scraper_profiles_edit)
        self._scraper_input_tabs.addTab(profiles_w, "Profile IDs")

        # Bulk Import tab
        csv_w = QWidget()
        csv_l = QVBoxLayout(csv_w)
        csv_l.setContentsMargins(0, 8, 0, 0)
        csv_l.setSpacing(10)
        csv_info = QLabel("Import a CSV file with one URL or profile per row.")
        csv_info.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px;")
        csv_l.addWidget(csv_info)
        self._scraper_csv_path = QLineEdit()
        self._scraper_csv_path.setPlaceholderText("No file selected...")
        self._scraper_csv_path.setReadOnly(True)
        self._scraper_csv_path.setFixedHeight(36)
        self._scraper_csv_path.setStyleSheet(f"""
            QLineEdit {{ background: #fff; color: {self.TEXT}; border: 1.5px solid {self.BORDER};
                          border-radius: 8px; padding: 0 12px; font-size: 13px; }}
        """)
        csv_l.addWidget(self._scraper_csv_path)
        browse_btn = QPushButton("Browse CSV...")
        browse_btn.setFixedHeight(34)
        browse_btn.setStyleSheet(f"""
            QPushButton {{ background: #F4F4F5; color: {self.TEXT}; border: 1.5px solid {self.BORDER};
                           border-radius: 8px; font-size: 13px; font-weight: 600; padding: 0 14px; }}
            QPushButton:hover {{ border-color: {self.ACCENT}; color: {self.ACCENT}; }}
        """)
        browse_btn.clicked.connect(self._browse_csv)
        csv_l.addWidget(browse_btn)
        csv_l.addStretch()
        self._scraper_input_tabs.addTab(csv_w, "Bulk Import (CSV)")

        li_l.addWidget(self._scraper_input_tabs)

        add_another = QPushButton("+ Add another input")
        add_another.setStyleSheet(f"color: {self.ACCENT}; font-size: 13px; font-weight: 600; border: none; padding: 4px 0;")
        add_another.setCursor(Qt.CursorShape.PointingHandCursor)
        li_l.addWidget(add_another)

        s2_card_l.addWidget(left_inp, 1)

        # Right: Inputs Added floating card
        inputs_panel = QWidget()
        inputs_panel.setStyleSheet(f"background: #F7F8FA; border-radius: 10px; padding: 4px;")
        ip_l = QVBoxLayout(inputs_panel)
        ip_l.setContentsMargins(12, 10, 12, 10)
        ip_l.setSpacing(10)
        ip_h = QLabel("Inputs Added")
        ip_h.setStyleSheet(f"color: {self.TEXT}; font-size: 12px; font-weight: 800;")
        ip_l.addWidget(ip_h)
        self._scraper_sum_total = QLabel("0")
        self._scraper_sum_total.setStyleSheet(f"color: {self.TEXT}; font-size: 36px; font-weight: 900; line-height: 1;")
        ip_l.addWidget(self._scraper_sum_total)
        tot_lbl = QLabel("Total")
        tot_lbl.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 11px;")
        ip_l.addWidget(tot_lbl)

        brk = QLabel("Breakdown:")
        brk.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 11px; font-weight: 700; margin-top: 4px;")
        ip_l.addWidget(brk)
        self._scraper_sum_posts_lbl = QLabel("0   Posts / URLs")
        self._scraper_sum_posts_lbl.setStyleSheet(f"color: {self.TEXT}; font-size: 12px;")
        ip_l.addWidget(self._scraper_sum_posts_lbl)
        self._scraper_sum_profiles_lbl = QLabel("0   Profile IDs")
        self._scraper_sum_profiles_lbl.setStyleSheet(f"color: {self.TEXT}; font-size: 12px;")
        ip_l.addWidget(self._scraper_sum_profiles_lbl)
        ip_l.addStretch()

        s2_card_l.addWidget(inputs_panel)

        fl.addWidget(s2_card)

        # ─────────────────────────────────────────────────────────────────────
        # SECTION 3 — CONFIGURE SCRAPE SETTINGS
        # ─────────────────────────────────────────────────────────────────────
        fl.addWidget(section_header(
            "3", "Configure Scrape Settings",
            "Set the time ranges and limits for scraping."))

        # Platform selector
        plat_w = QWidget()
        plat_w.setStyleSheet(f"background: {self.BG_CARD}; border: 1.5px solid {self.BORDER}; border-radius: 12px; padding: 14px 16px;")
        plat_l = QHBoxLayout(plat_w)
        plat_l.setContentsMargins(0, 0, 0, 0)
        plat_l.setSpacing(10)
        plat_l.addWidget(QLabel("Platform:"))
        plat_l.addSpacing(4)
        self._scraper_platform_group = QButtonGroup()
        self._scraper_platform_map = {0: "instagram", 1: "linkedin", 2: "reddit", 3: "twitter", 4: "facebook"}
        platform_names = ["Instagram", "LinkedIn", "Reddit", "X (Twitter)", "YouTube", "More"]
        for idx, name in enumerate(platform_names):
            btn = pill_btn(name, checked=(idx == 0))
            btn.setFixedHeight(32)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {'transparent' if idx != 0 else self.ACCENT};
                    color: {'#fff' if idx == 0 else self.TEXT};
                    border: 1.5px solid {'transparent' if idx == 0 else self.BORDER};
                    border-radius: 8px; font-size: 13px; font-weight: 700; padding: 0 16px;
                }}
                QPushButton:hover {{ border-color: {self.ACCENT}; color: {self.ACCENT}; }}
            """)
            self._scraper_platform_group.addButton(btn, idx)
            plat_l.addWidget(btn)
        plat_l.addStretch()
        fl.addWidget(plat_w)

        # Post Mode card | OR | Profile Mode card
        modes_l = QHBoxLayout()
        modes_l.setSpacing(12)

        # ── Card A: By Post / Content ────────────────────────────────────────
        card_a = card()
        ca_l = QVBoxLayout(card_a)
        ca_l.setContentsMargins(16, 14, 16, 14)
        ca_l.setSpacing(8)
        ca_hdr = QWidget()
        cah = QHBoxLayout(ca_hdr)
        cah.setContentsMargins(0, 0, 0, 0)
        cah.setSpacing(8)
        badge_a = QLabel("A")
        badge_a.setFixedSize(22, 22)
        badge_a.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge_a.setStyleSheet(f"background: {self.ACCENT}; color: #fff; border-radius: 11px; font-size: 11px; font-weight: 900;")
        cah.addWidget(badge_a)
        ca_title = QLabel("By Post / Content (URLs or IDs)")
        ca_title.setStyleSheet(f"color: {self.TEXT}; font-size: 13px; font-weight: 800;")
        cah.addWidget(ca_title, 1)
        ca_l.addWidget(ca_hdr)
        ca_sub = QLabel("We will scrape the comments / replies on these posts.")
        ca_sub.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px;")
        ca_l.addWidget(ca_sub)
        ca_l.addSpacing(4)
        self._scraper_post_comment_days = make_dropdown([
            "Last 7 days", "Last 14 days", "Last 30 days", "Last 60 days", "Last 90 days"
        ], 200)
        ca_l.addWidget(labeled_field("Comments / Replies Time Range", self._scraper_post_comment_days))
        ca_l.addStretch()
        modes_l.addWidget(card_a, 1)

        # OR separator
        or_lbl = QLabel("OR")
        or_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        or_lbl.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 13px; font-weight: 800; min-width: 36px;")
        modes_l.addWidget(or_lbl)

        # ── Card B: By Profile / User IDs ───────────────────────────────────
        card_b = card()
        cb_l = QVBoxLayout(card_b)
        cb_l.setContentsMargins(16, 14, 16, 14)
        cb_l.setSpacing(8)
        cb_hdr = QWidget()
        cbh = QHBoxLayout(cb_hdr)
        cbh.setContentsMargins(0, 0, 0, 0)
        cbh.setSpacing(8)
        badge_b = QLabel("B")
        badge_b.setFixedSize(22, 22)
        badge_b.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge_b.setStyleSheet(f"background: {self.ACCENT}; color: #fff; border-radius: 11px; font-size: 11px; font-weight: 900;")
        cbh.addWidget(badge_b)
        cb_title = QLabel("By Profile / User IDs")
        cb_title.setStyleSheet(f"color: {self.TEXT}; font-size: 13px; font-weight: 800;")
        cbh.addWidget(cb_title, 1)
        cb_l.addWidget(cb_hdr)
        cb_sub = QLabel("We will scrape posts from these profiles and their comments.")
        cb_sub.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px;")
        cb_l.addWidget(cb_sub)
        cb_l.addSpacing(4)
        self._scraper_profile_post_days = make_dropdown([
            "Last 30 days", "Last 60 days", "Last 90 days", "Last 180 days", "Last 365 days"
        ], 200)
        cb_l.addWidget(labeled_field("Post Time Range", self._scraper_profile_post_days))
        self._scraper_profile_comment_days = make_dropdown([
            "Last 7 days", "Last 14 days", "Last 30 days", "Last 60 days", "Last 90 days"
        ], 200)
        cb_l.addWidget(labeled_field("Comments / Replies Time Range", self._scraper_profile_comment_days))
        cb_l.addStretch()
        modes_l.addWidget(card_b, 1)

        fl.addLayout(modes_l)

        # ─────────────────────────────────────────────────────────────────────
        # SECTION 4 — MAX CAP LIMIT
        # ─────────────────────────────────────────────────────────────────────
        fl.addWidget(section_header(
            "4", "Max Cap Limit",
            "Set the maximum number of profiles to scrape."))

        cap_card = card()
        cap_inner = QHBoxLayout(cap_card)
        cap_inner.setContentsMargins(16, 14, 16, 14)
        cap_inner.setSpacing(12)
        self._scraper_max_cap_cb = QComboBox()
        self._scraper_max_cap_cb.addItems(["Infinite (no limit)", "50", "100", "250", "500", "1,000", "5,000"])
        self._scraper_max_cap_cb.setFixedHeight(36)
        self._scraper_max_cap_cb.setFixedWidth(200)
        self._scraper_max_cap_cb.setStyleSheet(f"""
            QComboBox {{
                background: #fff; color: {self.TEXT}; border: 1.5px solid {self.BORDER};
                border-radius: 8px; padding: 0 12px; font-size: 13px;
            }}
            QComboBox:focus {{ border-color: {self.ACCENT}; }}
        """)
        cap_inner.addWidget(self._scraper_max_cap_cb)
        badge_def = QLabel("Default")
        badge_def.setStyleSheet(f"background: #EDE9FE; color: {self.ACCENT}; border-radius: 6px; padding: 3px 10px; font-size: 11px; font-weight: 800;")
        cap_inner.addWidget(badge_def)
        cap_inner.addStretch()
        fl.addWidget(cap_card)

        # ─────────────────────────────────────────────────────────────────────
        # ADVANCED OPTIONS (collapsible)
        # ─────────────────────────────────────────────────────────────────────
        self._adv_collapsed = True
        self._adv_content = QWidget()
        adv_cl = QVBoxLayout(self._adv_content)
        adv_cl.setContentsMargins(0, 0, 0, 0)
        adv_cl.setSpacing(10)
        adv_placeholder = QLabel("Keywords, engagement filters, exclude lists, deduplication and more.")
        adv_placeholder.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px; padding: 10px 0;")
        adv_cl.addWidget(adv_placeholder)
        self._adv_content.setVisible(False)

        adv_toggle = QPushButton("Advanced Options (Optional)  ▼")
        adv_toggle.setStyleSheet(f"""
            QPushButton {{
                color: {self.TEXT_MUTED}; font-size: 13px; font-weight: 700;
                border: none; padding: 4px 0; background: transparent;
            }}
            QPushButton:hover {{ color: {self.ACCENT}; }}
        """)
        adv_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        fl.addWidget(adv_toggle)
        fl.addWidget(self._adv_content)

        def toggle_adv():
            self._adv_collapsed = not self._adv_collapsed
            self._adv_content.setVisible(not self._adv_collapsed)
            arrow = "▶" if self._adv_collapsed else "▼"
            adv_toggle.setText(f"Advanced Options (Optional)  {arrow}")

        adv_toggle.clicked.connect(toggle_adv)

        # CTA
        fl.addSpacing(8)
        cta_btn = QPushButton("Create & Start Scrape")
        cta_btn.setFixedHeight(46)
        cta_btn.setStyleSheet(f"""
            QPushButton {{
                background: #10B981; color: #fff; border-radius: 10px;
                font-size: 15px; font-weight: 800;
            }}
            QPushButton:hover {{ background: #059669; }}
        """)
        cta_btn.clicked.connect(self._do_create_and_scrape)
        fl.addWidget(cta_btn)
        cta_sub = QLabel("You can monitor progress and view results in the group once started.")
        cta_sub.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px;")
        fl.addWidget(cta_sub)

        scroll.setWidget(form)

        # ── RIGHT: Group Summary sidebar ──────────────────────────────────────
        summary = QWidget()
        summary.setFixedWidth(268)
        summary.setStyleSheet(f"background: {self.BG_CARD}; border: 1.5px solid {self.BORDER}; border-radius: 12px;")
        sl = QVBoxLayout(summary)
        sl.setContentsMargins(18, 18, 18, 18)
        sl.setSpacing(14)

        # Header
        sh = QLabel("Group Summary")
        sh.setStyleSheet(f"color: {self.TEXT}; font-size: 14px; font-weight: 900;")
        sl.addWidget(sh)

        # Summary rows helper
        def sum_row(label: str) -> tuple:
            lb = QLabel(label)
            lb.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 11px; font-weight: 600;")
            val = QLabel("—")
            val.setStyleSheet(f"color: {self.TEXT}; font-size: 13px; font-weight: 700;")
            return lb, val

        # Group Name
        gn_lb, self._ss_group_name = sum_row("Group Name")
        sl.addWidget(gn_lb)
        sl.addWidget(self._ss_group_name)

        # Platforms
        pl_lb, self._ss_platform = sum_row("Platforms")
        sl.addWidget(pl_lb)
        self._ss_platform.setStyleSheet(f"color: {self.ACCENT}; font-size: 13px; font-weight: 700;")
        sl.addWidget(self._ss_platform)

        # Inputs
        inp_lb = QLabel("Inputs")
        inp_lb.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 11px; font-weight: 600;")
        sl.addWidget(inp_lb)
        self._ss_inputs = QLabel("0 total")
        self._ss_inputs.setStyleSheet(f"color: {self.TEXT}; font-size: 16px; font-weight: 900;")
        sl.addWidget(self._ss_inputs)
        self._ss_posts_detail = QLabel("• 0 Posts / URLs")
        self._ss_posts_detail.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px;")
        sl.addWidget(self._ss_posts_detail)
        self._ss_profiles_detail = QLabel("• 0 Profile IDs")
        self._ss_profiles_detail.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px;")
        sl.addWidget(self._ss_profiles_detail)

        # Scrape Mode
        md_lb, self._ss_mode = sum_row("Scrape Mode")
        sl.addWidget(md_lb)
        self._ss_mode.setStyleSheet(f"color: {self.ACCENT}; font-size: 13px; font-weight: 700;")
        sl.addWidget(self._ss_mode)

        # Time Ranges
        tr_lb = QLabel("Time Ranges")
        tr_lb.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 11px; font-weight: 600;")
        sl.addWidget(tr_lb)
        self._ss_time_ranges = QWidget()
        trv = QVBoxLayout(self._ss_time_ranges)
        trv.setContentsMargins(0, 0, 0, 0)
        trv.setSpacing(4)
        self._ss_post_tr = QLabel("• Post Time Range: —")
        self._ss_post_tr.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px;")
        trv.addWidget(self._ss_post_tr)
        self._ss_comment_tr = QLabel("• Comments / Replies Time Range: —")
        self._ss_comment_tr.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px;")
        trv.addWidget(self._ss_comment_tr)
        sl.addWidget(self._ss_time_ranges)

        # Cap
        cap_lb, self._ss_cap = sum_row("Cap")
        sl.addWidget(cap_lb)
        sl.addWidget(self._ss_cap)

        # Dedup box
        sl.addSpacing(4)
        dedup = QWidget()
        dedup.setStyleSheet(f"background: #F0FDF4; border: 1.5px solid #86EFAC; border-radius: 8px; padding: 10px 12px;")
        dl = QVBoxLayout(dedup)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.setSpacing(3)
        dedup_title = QLabel("Smart Deduplication")
        dedup_title.setStyleSheet("color: #15803D; font-size: 12px; font-weight: 800;")
        dl.addWidget(dedup_title)
        dedup_body = QLabel("Profiles appearing across multiple inputs will be automatically deduplicated.")
        dedup_body.setWordWrap(True)
        dedup_body.setStyleSheet("color: #166534; font-size: 11px; line-height: 1.4;")
        dl.addWidget(dedup_body)
        sl.addWidget(dedup)

        sl.addStretch()

        root.addWidget(summary)

        # ── Signal wiring ─────────────────────────────────────────────────────
        self._scraper_platform_group.idClicked.connect(self._on_scraper_platform_changed)

        def _update():
            name = self._scraper_group_name.text()
            self._scraper_name_counter.setText(f"{len(name)}/80")
            # Count lines per tab
            posts = len([l for l in self._scraper_posts_edit.toPlainText().splitlines() if l.strip()])
            profiles = len([l for l in self._scraper_profiles_edit.toPlainText().splitlines() if l.strip()])
            total = posts + profiles
            self._scraper_sum_total.setText(str(total))
            self._scraper_sum_posts_lbl.setText(f"{posts}   Posts / URLs")
            self._scraper_sum_profiles_lbl.setText(f"{profiles}   Profile IDs")
            self._ss_group_name.setText(name if name else "Not set yet")
            self._ss_inputs.setText(f"{total} total")
            self._ss_posts_detail.setText(f"• {posts} Posts / URLs")
            self._ss_profiles_detail.setText(f"• {profiles} Profile IDs")
            # Mode
            if posts > 0 and profiles > 0:
                mode = "Mixed (Posts + Profiles)"
            elif posts > 0:
                mode = "Posts / URLs"
            elif profiles > 0:
                mode = "Profile IDs"
            else:
                mode = "—"
            self._ss_mode.setText(mode)
            # Cap
            cap = self._scraper_max_cap_cb.currentText()
            self._ss_cap.setText(cap)

        self._scraper_group_name.textChanged.connect(_update)
        self._scraper_posts_edit.textChanged.connect(_update)
        self._scraper_profiles_edit.textChanged.connect(_update)
        self._scraper_input_tabs.currentChanged.connect(_update)
        self._scraper_max_cap_cb.currentIndexChanged.connect(_update)

        # Time range updates
        def _update_time_ranges():
            # Post mode time range
            self._ss_post_tr.setText(f"• Post Time Range: {self._scraper_profile_post_days.currentText()} (profiles only)")
            self._ss_comment_tr.setText(f"• Comments / Replies Time Range: {self._scraper_post_comment_days.currentText()}")

        self._scraper_post_comment_days.currentIndexChanged.connect(_update_time_ranges)
        self._scraper_profile_post_days.currentIndexChanged.connect(_update_time_ranges)

        _update()
        _update_time_ranges()

        self._pages.addWidget(page)

    def _on_scraper_platform_changed(self, platform_id: int):
        platform = self._scraper_platform_map.get(platform_id, "?")
        labels = {"instagram": "Instagram", "linkedin": "LinkedIn", "reddit": "Reddit",
                  "twitter": "X (Twitter)", "facebook": "Facebook"}
        self._ss_platform.setText(labels.get(platform, "?"))
        self.status_bar.showMessage(f"Platform: {labels.get(platform, '?')}", 2000)

    def _update_scraper_summary(self):
        """Update the live summary sidebar."""
        active_tab = self._scraper_input_tabs.currentIndex()
        if active_tab == 0:
            items = len([l for l in self._scraper_posts_edit.toPlainText().splitlines() if l.strip()])
        elif active_tab == 1:
            items = len([l for l in self._scraper_profiles_edit.toPlainText().splitlines() if l.strip()])
        else:
            items = 0
        self._scraper_sum_items.setText(f"{items} input{'s' if items != 1 else ''}")

    def _browse_csv(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self, "Select CSV", "", "CSV Files (*.csv)")
        if path:
            self._scraper_csv_path.setText(path)

    def _do_create_and_scrape(self):
        """Validate form and trigger scrape."""
        group_name = self._scraper_group_name.text().strip()
        if not group_name:
            QMessageBox.warning(self, "Error", "Group name is required.")
            return

        platform_id = self._scraper_platform_group.checkedId()
        if platform_id < 0:
            QMessageBox.warning(self, "Error", "Please select a platform.")
            return
        platform = self._scraper_platform_map.get(platform_id, "instagram")

        active_tab = self._scraper_input_tabs.currentIndex()
        items = []
        if active_tab == 0:
            items = [l.strip() for l in self._scraper_posts_edit.toPlainText().splitlines() if l.strip()]
            gtype = "post"
        elif active_tab == 1:
            items = [l.strip() for l in self._scraper_profiles_edit.toPlainText().splitlines() if l.strip()]
            gtype = "id"
        else:
            csv_path = self._scraper_csv_path.text().strip()
            if not csv_path:
                QMessageBox.warning(self, "Error", "Please select a CSV file or enter inputs manually.")
                return
            try:
                with open(csv_path, encoding="utf-8") as f:
                    items = [l.strip() for l in f if l.strip()]
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Failed to read CSV: {e}")
                return
            gtype = "id"

        if not items:
            QMessageBox.warning(self, "Error", "No inputs provided.")
            return

        # Create group in DB
        try:
            result = self.db.insert("scrape_groups", {
                "name": group_name, "platform": platform, "group_type": gtype,
                "status": "active"
            })
            group_id = result.get("id")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to create group: {e}")
            return

        # Add items
        for item in items:
            self.db.insert("scrape_group_items", {
                "group_id": group_id, "item_value": item, "item_type": gtype
            })

        # Trigger scrape
        self._scrape_group(group_id, platform, gtype, None)
        self.status_bar.showMessage(f"Group '{group_name}' created and scrape started", 4000)

        # Clear form
        self._scraper_group_name.clear()
        self._scraper_posts_edit.clear()
        self._scraper_profiles_edit.clear()
        self._scraper_csv_path.clear()

        # Navigate to Groups page
        self._nav_list.setCurrentRow(1)
        self._refresh_groups_page()

    # ── Leads Page ─────────────────────────────────────────────────────────────

    def _build_leads_page(self):
        """Leads page — embeds the existing results tab leads sub-tab."""
        if not hasattr(self, "results_tab"):
            self._build_results_tab()

        page = QWidget()
        page.setStyleSheet(f"background: {self.BG};")
        root = QVBoxLayout(page)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        h = QHBoxLayout()
        t = QLabel("Leads")
        t.setStyleSheet(f"color: {self.TEXT}; font-size: 20px; font-weight: 900;")
        h.addWidget(t)
        h.addStretch()

        # Filters
        h.addWidget(QLabel("Platform:"))
        self._leads_platform_filter = QComboBox()
        self._leads_platform_filter.addItems(["All", "Instagram", "LinkedIn", "Reddit", "Twitter", "Facebook"])
        self._leads_platform_filter.currentIndexChanged.connect(self._filter_leads)
        h.addWidget(self._leads_platform_filter)

        h.addWidget(QLabel("ICP Score:"))
        self._leads_icp_filter = QComboBox()
        self._leads_icp_filter.addItems(["All", "High (80+)", "Medium (50-79)", "Low (<50)"])
        self._leads_icp_filter.currentIndexChanged.connect(self._filter_leads)
        h.addWidget(self._leads_icp_filter)

        export_btn = QPushButton("Export CSV")
        export_btn.clicked.connect(self._export_leads)
        h.addWidget(export_btn)
        root.addLayout(h)

        # Use the existing results_tab's leads table
        self._leads_page_container = QWidget()
        lc = QVBoxLayout(self._leads_page_container)
        lc.setContentsMargins(0, 0, 0, 0)
        # Hide the results_tabs wrapper and use the leads table directly
        # The leads_table is already built by _build_results_tab
        lc.addWidget(self.leads_table)
        root.addWidget(self._leads_page_container, 1)

        self._pages.addWidget(page)

    def _refresh_leads_page(self):
        self._load_leads()

    def _filter_leads(self):
        self._load_leads()

    def _export_leads(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "Export Leads", "leads.csv", "CSV Files (*.csv)")
        if not path:
            return
        try:
            rows = self.db.select("quantrix_prospects", eq="icp_status=eq.passed", select="*")
            if not rows:
                QMessageBox.information(self, "Export", "No leads to export.")
                return
            headers = list(rows[0].keys())
            import csv
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=headers)
                w.writeheader()
                w.writerows(rows)
            self.status_bar.showMessage(f"Exported {len(rows)} leads to {path}", 4000)
        except Exception as e:
            QMessageBox.warning(self, "Error", f"Export failed: {e}")

    # ── Enrichment Page ────────────────────────────────────────────────────────

    def _build_enrichment_page(self):
        page = QWidget()
        page.setStyleSheet(f"background: {self.BG};")
        root = QVBoxLayout(page)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        h = QHBoxLayout()
        t = QLabel("Enrichment")
        t.setStyleSheet(f"color: {self.TEXT}; font-size: 20px; font-weight: 900;")
        h.addWidget(t)
        h.addStretch()
        run_btn = QPushButton("▶ Run Enrichment Queue")
        run_btn.setStyleSheet(f"QPushButton {{ background: {self.ACCENT}; }}")
        run_btn.clicked.connect(self._run_enrichment_queue)
        h.addWidget(run_btn)
        root.addLayout(h)

        # Stats row
        stats = QHBoxLayout()
        stats.setSpacing(12)
        self._enr_pending_card = self._kpi_card("Pending", "0", "Items in queue")
        self._enr_running_card = self._kpi_card("Running", "0", "Currently processing")
        self._enr_done_card = self._kpi_card("Completed", "0", "Successfully enriched")
        self._enr_failed_card = self._kpi_card("Failed", "0", "Errors encountered")
        for card in [self._enr_pending_card, self._enr_running_card,
                     self._enr_done_card, self._enr_failed_card]:
            stats.addWidget(card, 1)
        root.addLayout(stats)

        # Queue table
        cntr = QWidget()
        cntr.setStyleSheet(f"background: {self.BG_CARD}; border: 1.5px solid {self.BORDER}; "
                            f"border-radius: 12px;")
        cl = QVBoxLayout(cntr)
        cl.setContentsMargins(16, 16, 16, 16)
        cl.addWidget(QLabel("Queue"))
        self._enr_table = QTableWidget()
        self._enr_table.setColumnCount(5)
        self._enr_table.setHorizontalHeaderLabels(
            ["ID", "Platform", "Status", "Contacts Found", "Created"])
        self._enr_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._enr_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._enr_table.verticalHeader().setVisible(False)
        cl.addWidget(self._enr_table)
        root.addWidget(cntr, 1)

        # Providers panel
        prov = QWidget()
        prov.setStyleSheet(f"background: {self.BG_CARD}; border: 1.5px solid {self.BORDER}; "
                            f"border-radius: 12px;")
        pl = QVBoxLayout(prov)
        pl.setContentsMargins(16, 16, 16, 16)
        pl.addWidget(QLabel("Data Providers"))
        prov_grid = QGridLayout()
        providers = [
            ("Clearbit", " enrichment", True),
            ("Hunter.io", " email finder", True),
            ("LinkedIn", " profile data", False),
            ("Apollo", " contact enrichment", False),
        ]
        for i, (name, desc, active) in enumerate(providers):
            pbtn = QPushButton(f"{name}\n{desc[1:]}")
            pbtn.setCheckable(True)
            pbtn.setChecked(active)
            pbtn.setStyleSheet(f"""
                QPushButton {{
                    background: {'#10B981' if active else '#F3F4F6'};
                    color: {'#fff' if active else '#6B7280'};
                    border: none; border-radius: 8px; padding: 10px;
                    font-size: 12px; font-weight: 700;
                }}
                QPushButton:hover {{ opacity: 0.85; }}
            """)
            prov_grid.addWidget(pbtn, i // 2, i % 2)
        pl.addLayout(prov_grid)
        root.addWidget(prov)

        self._pages.addWidget(page)

    def _refresh_enrichment_page(self):
        self._enr_table.setRowCount(0)
        try:
            jobs = self.db.select("enrichment_jobs", order="created_at.desc", limit=50) or []
            pending = running = done = failed = 0
            self._enr_table.setRowCount(len(jobs))
            for i, job in enumerate(jobs):
                status = job.get("status", "?")
                self._enr_table.setItem(i, 0, QTableWidgetItem(str(job.get("id", ""))[:8]))
                self._enr_table.setItem(i, 1, QTableWidgetItem(job.get("platform", "")))
                self._enr_table.setItem(i, 2, QTableWidgetItem(status.capitalize()))
                self._enr_table.setItem(i, 3, QTableWidgetItem(str(job.get("contacts_found", 0))))
                self._enr_table.setItem(i, 4, QTableWidgetItem(str(job.get("created_at", ""))[:16]))
                if status == "pending":
                    pending += 1
                elif status == "running":
                    running += 1
                elif status == "completed":
                    done += 1
                else:
                    failed += 1
            self._enr_pending_card._value_lbl.setText(str(pending))
            self._enr_running_card._value_lbl.setText(str(running))
            self._enr_done_card._value_lbl.setText(str(done))
            self._enr_failed_card._value_lbl.setText(str(failed))
        except Exception as e:
            log.warning("[ENRICHMENT] Refresh failed: %s", e)

    def _run_enrichment_queue(self):
        self.status_bar.showMessage("Starting enrichment queue...", 3000)

    # ── ICP Filters Page ──────────────────────────────────────────────────────

    def _build_icp_page(self):
        if not hasattr(self, "icp_tab"):
            self._build_icp_tab()
        page = QWidget()
        page.setStyleSheet(f"background: {self.BG};")
        root = QVBoxLayout(page)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)
        h = QHBoxLayout()
        t = QLabel("ICP Filters")
        t.setStyleSheet(f"color: {self.TEXT}; font-size: 20px; font-weight: 900;")
        h.addWidget(t)
        h.addStretch()
        save_btn = QPushButton("Save Configuration")
        save_btn.clicked.connect(self._save_icp_config)
        h.addWidget(save_btn)
        root.addLayout(h)
        root.addWidget(self.icp_tab, 1)
        self._pages.addWidget(page)

    # ── Exports Page ─────────────────────────────────────────────────────────

    def _build_exports_page(self):
        if not hasattr(self, "watchlist_tab"):
            self._build_watchlist_tab()
        page = QWidget()
        page.setStyleSheet(f"background: {self.BG};")
        root = QVBoxLayout(page)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)
        h = QHBoxLayout()
        t = QLabel("Exports")
        t.setStyleSheet(f"color: {self.TEXT}; font-size: 20px; font-weight: 900;")
        h.addWidget(t)
        h.addStretch()
        export_all_btn = QPushButton("Export All Data")
        export_all_btn.clicked.connect(self._export_all_data)
        h.addWidget(export_all_btn)
        root.addLayout(h)
        root.addWidget(self.watchlist_tab, 1)
        self._pages.addWidget(page)

    def _export_all_data(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, "Export All", "sp33d_export.csv", "CSV Files (*.csv)")
        if not path:
            return
        self.status_bar.showMessage("Exporting all data...", 3000)

    # ── Integrations Page ────────────────────────────────────────────────────

    def _build_integrations_page(self):
        if not hasattr(self, "war_room_tab"):
            self._build_war_room_tab()
        page = QWidget()
        page.setStyleSheet(f"background: {self.BG};")
        root = QVBoxLayout(page)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)
        h = QHBoxLayout()
        t = QLabel("Integrations")
        t.setStyleSheet(f"color: {self.TEXT}; font-size: 20px; font-weight: 900;")
        h.addWidget(t)
        h.addStretch()
        root.addLayout(h)

        # Integration cards
        cards = QWidget()
        cl = QHBoxLayout(cards)
        cl.setSpacing(12)

        integrations = [
            ("War Room", "AI-powered ICP analysis", "Open →", "war"),
            ("API Access", "Connect via REST or Webhooks", "Configure →", "api"),
            ("Slack", "Get notified in Slack channels", "Connect →", "slack"),
            ("HubSpot", "Sync leads to your CRM", "Connect →", "hubspot"),
        ]
        for name, desc, action, key in integrations:
            card = QWidget()
            card.setStyleSheet(f"""
                background: {self.BG_CARD}; border: 1.5px solid {self.BORDER};
                border-radius: 12px; padding: 16px;
            """)
            clw = QVBoxLayout(card)
            clw.setSpacing(6)
            clw.addWidget(QLabel(name))
            d = QLabel(desc)
            d.setStyleSheet(f"color: {self.TEXT_MUTED}; font-size: 12px;")
            clw.addWidget(d)
            clw.addStretch()
            act = QPushButton(action)
            act.setStyleSheet(f"""
                QPushButton {{ background: {self.ACCENT}; color: #fff; border-radius: 6px;
                               font-size: 12px; padding: 6px 12px; }}
                QPushButton:hover {{ background: {self.ACCENT_HOVER}; }}
            """)
            if key == "war":
                act.clicked.connect(lambda _, k=key: self._open_integration(k))
            clw.addWidget(act)
            cl.addWidget(card)
        root.addWidget(cards)

        # War room view
        war = QWidget()
        war.setStyleSheet(f"background: {self.BG_CARD}; border: 1.5px solid {self.BORDER}; "
                           f"border-radius: 12px;")
        war_l = QVBoxLayout(war)
        war_l.setContentsMargins(0, 0, 0, 0)
        war_l.addWidget(self.war_room_tab)
        root.addWidget(war, 1)

        self._pages.addWidget(page)

    def _open_integration(self, key: str):
        if key == "war":
            pass  # War room is already embedded

    # ── Settings Page ─────────────────────────────────────────────────────────

    def _build_settings_page(self):
        """Settings page — matches reference design exactly."""
        page = QWidget()
        page.setStyleSheet(f"background: #F7F8FA;")
        root = QHBoxLayout(page)
        root.setContentsMargins(24, 16, 24, 16)
        root.setSpacing(16)

        ACCENT2 = "#6C5CE7"
        CARD_BG = "#FFFFFF"
        CARD_RADIUS = "12px"

        # ── Left content column (tabs + cards) ─────────────────────────────────
        left = QWidget()
        leftLay = QVBoxLayout(left)
        leftLay.setContentsMargins(0, 0, 0, 0)
        leftLay.setSpacing(0)

        # Page header
        hdr = QWidget()
        hdr.setFixedHeight(56)
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(0, 0, 0, 0)
        title_col = QWidget()
        tc = QVBoxLayout(title_col)
        tc.setContentsMargins(0, 0, 0, 0)
        tc.setSpacing(2)
        t1 = QLabel("Settings")
        t1.setStyleSheet("color: #18181B; font-size: 20px; font-weight: 900;")
        t2 = QLabel("Manage your account, preferences, data providers, and workspace settings.")
        t2.setStyleSheet("color: #71717A; font-size: 12px;")
        tc.addWidget(t1)
        tc.addWidget(t2)
        hl.addWidget(title_col, 1)
        # Top-right icons
        help_btn = QPushButton("?")
        help_btn.setFixedSize(32, 32)
        help_btn.setStyleSheet(f"""
            QPushButton {{
                background: {CARD_BG}; color: #71717A; border: 1.5px solid #E4E4E7;
                border-radius: 8px; font-size: 16px; font-weight: 700;
            }}
            QPushButton:hover {{ border-color: {ACCENT2}; color: {ACCENT2}; }}
        """)
        bell_btn = QPushButton("🔔")
        bell_btn.setFixedSize(32, 32)
        bell_btn.setStyleSheet(f"""
            QPushButton {{
                background: {CARD_BG}; border: 1.5px solid #E4E4E7;
                border-radius: 8px; font-size: 14px;
            }}
            QPushButton:hover {{ border-color: {ACCENT2}; }}
        """)
        av_btn = QLabel("AR")
        av_btn.setFixedSize(36, 36)
        av_btn.setAlignment(Qt.AlignmentFlag.AlignCenter)
        av_btn.setStyleSheet(f"""
            background: {ACCENT2}; color: #fff; border-radius: 18px;
            font-size: 12px; font-weight: 800;
        """)
        hl.addWidget(help_btn)
        hl.addWidget(bell_btn)
        hl.addWidget(av_btn)
        leftLay.addWidget(hdr)

        # Tabs
        self._settings_tabs = QTabWidget()
        self._settings_tabs.setStyleSheet(f"""
            QTabWidget {{ background: transparent; }}
            QTabBar {{
                background: transparent;
                border-bottom: 1.5px solid #E4E4E7;
            }}
            QTabBar::tab {{
                background: transparent; color: #71717A;
                padding: 8px 0px; font-size: 13px; font-weight: 600;
                border: none; border-bottom: 2px solid transparent;
                margin-right: 20px; padding-bottom: 10px;
            }}
            QTabBar::tab:selected {{
                color: {ACCENT2}; border-bottom-color: {ACCENT2};
            }}
            QTabBar::tab:hover:!selected {{ color: #18181B; }}
        """)
        self._settings_tabs.addTab(self._settings_account_tab2(ACCENT2, CARD_BG, CARD_RADIUS), "Account")
        self._settings_tabs.addTab(self._settings_workspace_tab2(ACCENT2, CARD_BG, CARD_RADIUS), "Workspace")
        self._settings_tabs.addTab(self._settings_providers_tab2(ACCENT2, CARD_BG, CARD_RADIUS), "Data Providers")
        self._settings_tabs.addTab(self._settings_billing_tab2(ACCENT2, CARD_BG, CARD_RADIUS), "Billing")
        self._settings_tabs.addTab(self._settings_notifications_tab(ACCENT2, CARD_BG, CARD_RADIUS), "Notifications")
        self._settings_tabs.addTab(self._settings_api_tab2(ACCENT2, CARD_BG, CARD_RADIUS), "API & Webhooks")
        self._settings_tabs.addTab(self._settings_security_tab(ACCENT2, CARD_BG, CARD_RADIUS), "Security")
        self._settings_tabs.addTab(self._settings_preferences_tab(ACCENT2, CARD_BG, CARD_RADIUS), "Preferences")
        leftLay.addWidget(self._settings_tabs, 1)

        # ── Right sidebar panels ───────────────────────────────────────────────
        right = QWidget()
        right.setFixedWidth(260)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(12)

        # Your Plan card
        plan_card = self._make_settings_card(CARD_BG, CARD_RADIUS)
        pc = QVBoxLayout(plan_card)
        pc.setContentsMargins(16, 14, 16, 14)
        pc.setSpacing(8)
        ph = QHBoxLayout()
        ph.setSpacing(6)
        QLabel("Your Plan").setStyleSheet("color: #18181B; font-size: 13px; font-weight: 800;")
        plan_badge = QLabel("Pro Plan")
        plan_badge.setFixedHeight(20)
        plan_badge.setStyleSheet(f"""
            background: {ACCENT2}; color: #fff; border-radius: 10px;
            font-size: 10px; font-weight: 800; padding: 0 8px;
        """)
        ph.addWidget(QLabel("Your Plan"))
        ph.addWidget(plan_badge)
        ph.addStretch()
        pc.addLayout(ph)
        cred_num = QLabel("128,540 / 300,000")
        cred_num.setStyleSheet("color: #18181B; font-size: 15px; font-weight: 900;")
        pc.addWidget(cred_num)
        # Progress bar
        pbar = QWidget()
        pbar.setFixedHeight(6)
        pbar.setStyleSheet(f"""
            background: #F4F4F5; border-radius: 3px;
        """)
        pb_lay = QHBoxLayout(pbar)
        pb_lay.setContentsMargins(0, 0, 0, 0)
        used_bar = QWidget()
        used_bar.setFixedWidth(126)
        used_bar.setStyleSheet(f"background: {ACCENT2}; border-radius: 3px;")
        pb_lay.addWidget(used_bar)
        pb_lay.addStretch()
        pc.addWidget(pbar)
        renew = QLabel("Renews on Jun 15, 2026")
        renew.setStyleSheet("color: #71717A; font-size: 11px;")
        pc.addWidget(renew)
        mb = QPushButton("Manage Billing")
        mb.setFixedHeight(34)
        mb.setStyleSheet(f"""
            QPushButton {{
                background: {CARD_BG}; color: {ACCENT2};
                border: 1.5px solid {ACCENT2};
                border-radius: 8px; font-size: 12px; font-weight: 700;
            }}
            QPushButton:hover {{ background: {ACCENT2}; color: #fff; }}
        """)
        mb.clicked.connect(lambda: self.status_bar.showMessage("Billing portal opening...", 3000))
        pc.addWidget(mb)
        rl.addWidget(plan_card)

        # Workspace Summary card
        ws_card = self._make_settings_card(CARD_BG, CARD_RADIUS)
        wc = QVBoxLayout(ws_card)
        wc.setContentsMargins(16, 14, 16, 14)
        wc.setSpacing(10)
        QLabel("Workspace Summary").setStyleSheet("color: #18181B; font-size: 13px; font-weight: 800;")
        wc.addWidget(QLabel("Workspace Summary"))
        for label, val in [("Members", "3"), ("Groups", "24"), ("Leads", "7,842"), ("Enrichments", "18,392")]:
            row = QHBoxLayout()
            row.setSpacing(4)
            row.addWidget(QLabel(label))
            row.addWidget(QLabel(val))
            if label == "Members":
                row.addStretch()
                mg = QPushButton("Manage")
                mg.setFixedSize(60, 22)
                mg.setStyleSheet(f"""
                    QPushButton {{
                        background: transparent; color: {ACCENT2};
                        border: 1.5px solid {ACCENT2};
                        border-radius: 6px; font-size: 10px; font-weight: 700;
                    }}
                    QPushButton:hover {{ background: {ACCENT2}; color: #fff; }}
                """)
                row.addWidget(mg)
            for w in [row.itemAt(0).widget(), row.itemAt(1).widget()]:
                w.setStyleSheet("color: #18181B; font-size: 13px;")
            wc.addLayout(row)
        rl.addWidget(ws_card)

        # Need Help card
        help_card = self._make_settings_card(CARD_BG, CARD_RADIUS)
        hc = QVBoxLayout(help_card)
        hc.setContentsMargins(16, 14, 16, 14)
        hc.setSpacing(0)
        QLabel("Need Help?").setStyleSheet("color: #18181B; font-size: 13px; font-weight: 800;")
        hc.addWidget(QLabel("Need Help?"))
        hc.setSpacing(4)
        for icon, text, sub in [
            ("📄", "Documentation", "Learn how to use SP33D"),
            ("🎬", "Video Tutorials", "Watch step-by-step guides"),
            ("💬", "Contact Support", "We're here to help"),
        ]:
            item = QWidget()
            item.setStyleSheet("background: transparent;")
            ir = QHBoxLayout(item)
            ir.setContentsMargins(0, 6, 0, 6)
            ir.setSpacing(10)
            ic = QLabel(icon)
            ic.setFixedWidth(20)
            ic.setStyleSheet("font-size: 14px;")
            txt = QWidget()
            tt = QVBoxLayout(txt)
            tt.setContentsMargins(0, 0, 0, 0)
            tt.setSpacing(0)
            tl = QLabel(text)
            tl.setStyleSheet("color: #18181B; font-size: 12px; font-weight: 700;")
            ts = QLabel(sub)
            ts.setStyleSheet("color: #71717A; font-size: 11px;")
            tt.addWidget(tl)
            tt.addWidget(ts)
            ar = QLabel("›")
            ar.setStyleSheet("color: #71717A; font-size: 16px; font-weight: 700;")
            ir.addWidget(ic)
            ir.addWidget(txt, 1)
            ir.addWidget(ar)
            hc.addWidget(item)
        rl.addWidget(help_card)
        rl.addStretch()

        root.addWidget(left, 1)
        root.addWidget(right)
        self._pages.addWidget(page)

    def _make_settings_card(self, bg: str, radius: str) -> QWidget:
        w = QWidget()
        w.setStyleSheet(f"background: {bg}; border-radius: {radius};")
        return w

    # ── Settings sub-tabs ───────────────────────────────────────────────────────

    def _base_settings_tab(self, accent: str, card_bg: str, radius: str) -> QWidget:
        """Scrollable container for each settings tab."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setStyleSheet(f"""
            QScrollArea {{ background: transparent; border: none; }}
            QScrollBar:vertical {{ background: transparent; width: 5px; margin: 4px 0; }}
            QScrollBar::handle:vertical {{
                background: #D4D4D8; border-radius: 3px; min-height: 40px;
            }}
            QScrollBar::handle:vertical:hover {{ background: #A1A1AA; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
        inner = QWidget()
        inner.setStyleSheet(f"background: transparent;")
        scroll.setWidget(inner)
        return scroll

    def _settings_card(self, accent: str, card_bg: str, radius: str,
                       title: str, subtitle: str) -> QWidget:
        card = QWidget()
        card.setStyleSheet(f"background: {card_bg}; border-radius: {radius};")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(4)
        t = QLabel(title)
        t.setStyleSheet("color: #18181B; font-size: 14px; font-weight: 800;")
        s = QLabel(subtitle)
        s.setStyleSheet("color: #71717A; font-size: 12px;")
        lay.addWidget(t)
        lay.addWidget(s)
        return card

    def _input_style(self, accent: str) -> str:
        return f"""
            QLineEdit, QComboBox {{
                background: #F7F8FA; color: #18181B;
                border: 1.5px solid #E4E4E7; border-radius: 8px;
                padding: 8px 12px; font-size: 13px;
            }}
            QLineEdit:focus, QComboBox:focus {{ border-color: {accent}; background: #fff; }}
        """

    def _settings_account_tab2(self, accent: str, card_bg: str, radius: str) -> QWidget:
        scroll = self._base_settings_tab(accent, card_bg, radius)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 16, 0, 0)
        il.setSpacing(16)

        # Description text directly under "Account Settings" header (OUTSIDE card)
        desc = QLabel("Manage your personal account information.")
        desc.setStyleSheet("color: #71717A; font-size: 13px; padding-bottom: 4px;")
        il.addWidget(desc)

        # Card with form content only (no internal title/subtitle)
        acct = QWidget()
        acct.setStyleSheet(f"background: {card_bg}; border-radius: {radius};")
        al = QVBoxLayout(acct)
        al.setContentsMargins(24, 20, 24, 20)
        al.setSpacing(20)

        row1 = QHBoxLayout()
        row1.setSpacing(32)

        # ── Left: form fields ──────────────────────────────────────────────
        left_w = QWidget()
        ll = QVBoxLayout(left_w)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(16)

        def labeled_field(label_text: str, le: QLineEdit) -> QWidget:
            w = QWidget()
            l = QVBoxLayout(w)
            l.setContentsMargins(0, 0, 0, 0)
            l.setSpacing(5)
            lbl = QLabel(label_text)
            lbl.setStyleSheet("color: #71717A; font-size: 12px; font-weight: 600;")
            l.addWidget(lbl)
            l.addWidget(le)
            return w

        def make_input(placeholder: str = "") -> QLineEdit:
            le = QLineEdit()
            le.setFixedHeight(36)
            if placeholder:
                le.setPlaceholderText(placeholder)
            le.setStyleSheet(self._input_style(accent))
            return le

        self._set_name = make_input("Enter your full name")
        self._set_name.setText("Alex Robinson")
        ll.addWidget(labeled_field("Full Name", self._set_name))

        self._set_email = make_input("Enter your email address")
        self._set_email.setText("alex.robinson@example.com")
        ll.addWidget(labeled_field("Email Address", self._set_email))

        # Time Zone + Language on same row, equal width
        tz_lang = QHBoxLayout()
        tz_lang.setSpacing(12)

        tz_col = QVBoxLayout()
        tz_col.setSpacing(5)
        tz_lbl = QLabel("Time Zone")
        tz_lbl.setStyleSheet("color: #71717A; font-size: 12px; font-weight: 600;")
        self._set_tz = QComboBox()
        self._set_tz.setFixedHeight(36)
        self._set_tz.addItems([
            "(GMT+5:30) Asia/Kolkata",
            "(GMT-5) US/Eastern",
            "(GMT+0) UTC",
            "(GMT+1) Europe/London",
            "(GMT-8) US/Pacific",
            "(GMT+9) Asia/Tokyo",
        ])
        self._set_tz.setCurrentText("(GMT+5:30) Asia/Kolkata")
        self._set_tz.setStyleSheet(self._input_style(accent))
        tz_col.addWidget(tz_lbl)
        tz_col.addWidget(self._set_tz)

        lang_col = QVBoxLayout()
        lang_col.setSpacing(5)
        lang_lbl = QLabel("Language")
        lang_lbl.setStyleSheet("color: #71717A; font-size: 12px; font-weight: 600;")
        self._set_lang = QComboBox()
        self._set_lang.setFixedHeight(36)
        self._set_lang.addItems(["English", "Spanish", "French", "German", "Portuguese", "Japanese"])
        self._set_lang.setStyleSheet(self._input_style(accent))
        lang_col.addWidget(lang_lbl)
        lang_col.addWidget(self._set_lang)

        tz_lang.addLayout(tz_col, 1)
        tz_lang.addLayout(lang_col, 1)
        ll.addLayout(tz_lang)
        ll.addStretch()

        # ── Right: Profile Photo + Password ────────────────────────────────
        right_w = QWidget()
        rl = QVBoxLayout(right_w)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(24)

        photo_box = QWidget()
        photo_l = QVBoxLayout(photo_box)
        photo_l.setSpacing(8)
        photo_l.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        av = QLabel("AR")
        av.setFixedSize(72, 72)
        av.setAlignment(Qt.AlignmentFlag.AlignCenter)
        av.setStyleSheet(f"background: {accent}; color: #fff; border-radius: 36px; font-size: 24px; font-weight: 900;")
        photo_l.addWidget(av)
        ch_photo = QPushButton("Change Photo")
        ch_photo.setFixedHeight(32)
        ch_photo.setFixedWidth(120)
        ch_photo.setStyleSheet(f"""
            QPushButton {{ background: {card_bg}; color: {accent}; border: 1.5px solid {accent}; border-radius: 8px; font-size: 12px; font-weight: 700; }}
            QPushButton:hover {{ background: {accent}; color: #fff; }}
        """)
        photo_l.addWidget(ch_photo, alignment=Qt.AlignmentFlag.AlignHCenter)
        hint = QLabel("JPG, PNG up to 2MB")
        hint.setStyleSheet("color: #A1A1AA; font-size: 11px;")
        hint.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        photo_l.addWidget(hint)

        pwd_label = QLabel("Change Password")
        pwd_label.setStyleSheet("color: #18181B; font-size: 13px; font-weight: 700;")
        pwd_lbl_wrap = QWidget()
        pwd_lbl_l = QVBoxLayout(pwd_lbl_wrap)
        pwd_lbl_l.setContentsMargins(0, 0, 0, 0)
        pwd_lbl_l.setSpacing(6)
        pwd_lbl_l.addWidget(pwd_label)
        pwd_btn = QPushButton("Update Password")
        pwd_btn.setFixedHeight(32)
        pwd_btn.setFixedWidth(140)
        pwd_btn.setStyleSheet(f"""
            QPushButton {{ background: {card_bg}; color: {accent}; border: 1.5px solid {accent}; border-radius: 8px; font-size: 12px; font-weight: 700; }}
            QPushButton:hover {{ background: {accent}; color: #fff; }}
        """)
        pwd_btn.clicked.connect(self._on_update_password)
        pwd_lbl_l.addWidget(pwd_btn)
        pwd_hint = QLabel("Last changed 45 days ago")
        pwd_hint.setStyleSheet("color: #A1A1AA; font-size: 11px;")
        pwd_lbl_l.addWidget(pwd_hint)
        pwd_lbl_l.addStretch()

        rl.addWidget(photo_box)
        rl.addWidget(pwd_lbl_wrap)
        rl.addStretch()

        row1.addWidget(left_w, 1)
        row1.addWidget(right_w, 0)
        al.addLayout(row1)

        # Save Changes — bottom-right
        save_row = QHBoxLayout()
        save_row.addStretch()
        save_btn = QPushButton("Save Changes")
        save_btn.setFixedSize(140, 38)
        save_btn.setStyleSheet(f"""
            QPushButton {{ background: {accent}; color: #fff; border-radius: 8px; font-size: 13px; font-weight: 800; }}
            QPushButton:hover {{ background: #5A4BD6; }}
        """)
        save_btn.clicked.connect(self._on_save_account_settings)
        save_row.addWidget(save_btn)
        al.addLayout(save_row)

        il.addWidget(acct)
        scroll.setWidget(inner)
        return scroll

    def _on_save_account_settings(self):
        name = self._set_name.text().strip()
        email = self._set_email.text().strip()
        if not name:
            self.status_bar.showMessage("Full name cannot be empty", 4000)
            self._set_name.setFocus()
            return
        if not email or "@" not in email or "." not in email:
            self.status_bar.showMessage("Please enter a valid email address", 4000)
            self._set_email.setFocus()
            return
        self.status_bar.showMessage("Changes saved successfully", 3000)

    def _on_update_password(self):
        from PySide6.QtWidgets import QDialog
        dlg = QDialog(self)
        dlg.setWindowTitle("Update Password")
        dlg.setFixedSize(400, 280)
        dlg.setStyleSheet("background: #F7F8FA;")

        lay = QVBoxLayout(dlg)
        lay.setSpacing(14)

        hdr = QLabel("Update Password")
        hdr.setStyleSheet("font-size: 16px; font-weight: 800; color: #18181B;")
        lay.addWidget(hdr)

        cur = QLineEdit()
        cur.setPlaceholderText("Current password")
        cur.setEchoMode(QLineEdit.EchoMode.Password)
        cur.setFixedHeight(36)
        cur.setStyleSheet("background: #fff; border: 1.5px solid #E4E4E7; border-radius: 8px; padding: 0 12px;")

        new_pw = QLineEdit()
        new_pw.setPlaceholderText("New password")
        new_pw.setEchoMode(QLineEdit.EchoMode.Password)
        new_pw.setFixedHeight(36)
        new_pw.setStyleSheet("background: #fff; border: 1.5px solid #E4E4E7; border-radius: 8px; padding: 0 12px;")

        conf = QLineEdit()
        conf.setPlaceholderText("Confirm new password")
        conf.setEchoMode(QLineEdit.EchoMode.Password)
        conf.setFixedHeight(36)
        conf.setStyleSheet("background: #fff; border: 1.5px solid #E4E4E7; border-radius: 8px; padding: 0 12px;")

        def _do_update():
            if not cur.text():
                self.status_bar.showMessage("Current password is required", 3000)
                return
            if not new_pw.text():
                self.status_bar.showMessage("New password is required", 3000)
                return
            if new_pw.text() != conf.text():
                self.status_bar.showMessage("Passwords do not match", 3000)
                return
            if len(new_pw.text()) < 8:
                self.status_bar.showMessage("Password must be at least 8 characters", 3000)
                return
            dlg.accept()
            self.status_bar.showMessage("Password updated successfully", 3000)

        save_pw = QPushButton("Update Password")
        save_pw.setFixedHeight(38)
        save_pw.setStyleSheet(f"background: {self.ACCENT}; color: #fff; border-radius: 8px; font-size: 13px; font-weight: 800;")
        save_pw.clicked.connect(_do_update)

        lay.addWidget(cur)
        lay.addWidget(new_pw)
        lay.addWidget(conf)
        lay.addWidget(save_pw)
        dlg.exec()

    def _settings_workspace_tab2(self, accent: str, card_bg: str, radius: str) -> QWidget:
        scroll = self._base_settings_tab(accent, card_bg, radius)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 16, 0, 0)
        il.setSpacing(16)

        ws_card = self._settings_card(accent, card_bg, radius,
            "Workspace Settings", "Manage your workspace details and preferences.")
        wl = QVBoxLayout(ws_card)
        wl.setSpacing(16)

        ws_row = QHBoxLayout()
        ws_row.setSpacing(16)

        left_w = QWidget()
        lf = QFormLayout(left_w)
        lf.setContentsMargins(0, 0, 0, 0)
        lf.setSpacing(14)
        self._set_ws_name = QLineEdit()
        self._set_ws_name.setFixedHeight(36)
        self._set_ws_name.setPlaceholderText("Acme Growth")
        self._set_ws_name.setText("Acme Growth")
        self._set_ws_name.setStyleSheet(self._input_style(accent))
        lf.addRow("Workspace Name", self._set_ws_name)

        plat_combo = QComboBox()
        plat_combo.setFixedHeight(36)
        plat_combo.addItems(["LinkedIn", "Instagram", "Twitter", "Reddit", "Facebook"])
        plat_combo.setStyleSheet(self._input_style(accent))
        tz_combo = QComboBox()
        tz_combo.setFixedHeight(36)
        tz_combo.addItems(["(GMT+5:30) Asia/Kolkata", "(GMT-5) US/Eastern", "(GMT+0) UTC"])
        tz_combo.setStyleSheet(self._input_style(accent))
        def make_vbox(label: str, w: QWidget) -> QWidget:
            c = QWidget()
            v = QVBoxLayout(c)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(4)
            l = QLabel(label)
            l.setStyleSheet("color: #71717A; font-size: 12px; font-weight: 600;")
            v.addWidget(l)
            v.addWidget(w)
            return c
        lf.addRow(make_vbox("Default Platform for Scraper", plat_combo))
        lf.addRow(make_vbox("Default Timezone", tz_combo))

        right_w = QWidget()
        rf = QVBoxLayout(right_w)
        rf.setSpacing(8)
        logo_lbl = QLabel("A")
        logo_lbl.setFixedSize(72, 72)
        logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_lbl.setStyleSheet(f"""
            background: #F4F4F5; color: #18181B; border-radius: 12px;
            font-size: 32px; font-weight: 900; border: 2px dashed #D4D4D8;
        """)
        ch_logo = QPushButton("Change Logo")
        ch_logo.setFixedHeight(30)
        ch_logo.setStyleSheet(f"""
            QPushButton {{
                background: {card_bg}; color: {accent};
                border: 1.5px solid {accent};
                border-radius: 8px; font-size: 12px; font-weight: 700;
            }}
            QPushButton:hover {{ background: {accent}; color: #fff; }}
        """)
        logo_hint = QLabel("JPG, PNG up to 2MB")
        logo_hint.setStyleSheet("color: #A1A1AA; font-size: 11px;")
        logo_hint.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        rf.addWidget(logo_lbl, 0, Qt.AlignmentFlag.AlignHCenter)
        rf.addWidget(ch_logo, 0, Qt.AlignmentFlag.AlignHCenter)
        rf.addWidget(logo_hint)

        ws_row.addWidget(left_w, 1)
        ws_row.addWidget(right_w, 0)

        save_row = QHBoxLayout()
        save_row.addStretch()
        save_btn = QPushButton("Save Changes")
        save_btn.setFixedSize(130, 36)
        save_btn.setStyleSheet(f"""
            QPushButton {{ background: {accent}; color: #fff; border-radius: 8px; font-size: 13px; font-weight: 800; }}
            QPushButton:hover {{ background: #5A4BD6; }}
        """)
        save_btn.clicked.connect(lambda: self.status_bar.showMessage("Workspace saved", 3000))
        save_row.addWidget(save_btn)

        wl.addLayout(ws_row)
        wl.addLayout(save_row)
        il.addWidget(ws_card)
        scroll.setWidget(inner)
        return scroll

    def _settings_providers_tab2(self, accent: str, card_bg: str, radius: str) -> QWidget:
        scroll = self._base_settings_tab(accent, card_bg, radius)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 16, 0, 0)
        il.setSpacing(16)

        dp_card = self._settings_card(accent, card_bg, radius,
            "Data Providers", "Manage and prioritize the data providers used for enrichment.")
        dpl = QVBoxLayout(dp_card)
        dpl.setSpacing(0)

        # Table
        table = QTableWidget()
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels(["Provider", "Data Types", "Success Rate", "Status", "Priority", "Actions"])
        table.setRowCount(5)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.setColumnWidth(0, 110)
        table.setColumnWidth(1, 180)
        table.setColumnWidth(2, 100)
        table.setColumnWidth(3, 110)
        table.setColumnWidth(4, 70)
        table.setColumnWidth(5, 60)
        table.setMinimumHeight(220)
        table.setStyleSheet(f"""
            QTableWidget {{
                background: {card_bg}; border: none; border-radius: 8px;
                font-size: 12px; gridline-color: #F4F4F5;
            }}
            QHeaderView::section {{
                background: #F7F8FA; color: #71717A;
                font-size: 11px; font-weight: 700; padding: 10px 12px;
                border: none; border-bottom: 1.5px solid #E4E4E7;
            }}
            QTableWidget::item {{
                padding: 10px 12px; color: #18181B;
                border-bottom: 1px solid #F4F4F5;
            }}
            QTableWidget::item:selected {{ background: #EDE9FE; color: {accent}; }}
        """)

        providers_data = [
            ("Apollo", "Email, Phone, Company, Location", "98%", "Connected", "1"),
            ("ZoomInfo", "Email, Phone, Company", "97%", "Connected", "2"),
            ("Clearbit", "Email, Company, Location", "95%", "Connected", "3"),
            ("Hunter", "Email, Phone", "96%", "Connected", "4"),
            ("Snov.io", "Email, Phone, Company", "93%", "Connected", "5"),
        ]
        for row_i, (name, types, rate, status, pri) in enumerate(providers_data):
            table.setItem(row_i, 0, QTableWidgetItem(name))
            table.item(row_i, 0).setTextAlignment(Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row_i, 1, QTableWidgetItem(types))
            table.item(row_i, 1).setTextAlignment(Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row_i, 2, QTableWidgetItem(rate))
            table.item(row_i, 2).setTextAlignment(Qt.AlignmentFlag.AlignVCenter)
            # Status badge
            status_item = QTableWidgetItem(status)
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row_i, 3, status_item)
            table.item(row_i, 3).setBackground(QColor("#DCFCE7"))
            table.item(row_i, 3).setForeground(QColor("#166534"))
            table.setItem(row_i, 4, QTableWidgetItem(pri))
            table.item(row_i, 4).setTextAlignment(Qt.AlignmentFlag.AlignVCenter)
            # Actions dot
            dots = QPushButton("⋮")
            dots.setFixedSize(30, 24)
            dots.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; color: #71717A; border: none;
                    font-size: 16px; font-weight: 700;
                }}
                QPushButton:hover {{ color: {accent}; }}
            """)
            table.setCellWidget(row_i, 5, dots)

        dpl.addWidget(table)

        add_prov = QPushButton("+ Add Provider")
        add_prov.setFixedHeight(34)
        add_prov.setStyleSheet(f"""
            QPushButton {{
                background: {card_bg}; color: {accent};
                border: 1.5px solid {accent};
                border-radius: 8px; font-size: 12px; font-weight: 700;
            }}
            QPushButton:hover {{ background: {accent}; color: #fff; }}
        """)
        dpl.addWidget(add_prov)
        il.addWidget(dp_card)
        scroll.setWidget(inner)
        return scroll

    def _settings_billing_tab2(self, accent: str, card_bg: str, radius: str) -> QWidget:
        scroll = self._base_settings_tab(accent, card_bg, radius)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 16, 0, 0)
        il.setSpacing(16)

        bil_card = self._settings_card(accent, card_bg, radius,
            "Billing", "Manage your subscription and payment details.")
        bl = QVBoxLayout(bil_card)
        bl.setSpacing(16)
        plan_row = QHBoxLayout()
        plan_row.setSpacing(8)
        pl = QLabel("Pro Plan")
        pl.setStyleSheet(f"color: {accent}; font-size: 22px; font-weight: 900;")
        badge = QLabel("Active")
        badge.setFixedHeight(22)
        badge.setStyleSheet("background: #DCFCE7; color: #166534; border-radius: 11px; font-size: 11px; font-weight: 700; padding: 0 8px;")
        plan_row.addWidget(pl)
        plan_row.addWidget(badge)
        plan_row.addStretch()
        bl.addLayout(plan_row)
        bl.addWidget(QLabel("Unlimited groups · Unlimited enrichment · Priority support"))
        bl.addSpacing(8)
        # Billing table
        btab = QTableWidget()
        btab.setColumnCount(4)
        btab.setRowCount(2)
        btab.setHorizontalHeaderLabels(["Description", "Qty", "Unit Price", "Amount"])
        btab.setItem(0, 0, QTableWidgetItem("Pro Plan (Monthly)"))
        btab.setItem(0, 1, QTableWidgetItem("1"))
        btab.setItem(0, 2, QTableWidgetItem("$99.00"))
        btab.setItem(0, 3, QTableWidgetItem("$99.00"))
        btab.setItem(1, 0, QTableWidgetItem("Additional Credits (50k)"))
        btab.setItem(1, 1, QTableWidgetItem("1"))
        btab.setItem(1, 2, QTableWidgetItem("$29.00"))
        btab.setItem(1, 3, QTableWidgetItem("$29.00"))
        btab.setMinimumHeight(80)
        btab.setStyleSheet(f"""
            QTableWidget {{ background: #F7F8FA; border: none; border-radius: 8px; font-size: 12px; }}
            QHeaderView::section {{ background: #EEEEF0; color: #71717A; font-size: 11px; font-weight: 700; padding: 8px 12px; border: none; }}
            QTableWidget::item {{ padding: 8px 12px; color: #18181B; }}
        """)
        btab.setColumnWidth(0, 200)
        btab.setColumnWidth(1, 60)
        btab.setColumnWidth(2, 100)
        btab.setColumnWidth(3, 80)
        bl.addWidget(btab)
        tot = QLabel("Total: $128.00 / month")
        tot.setStyleSheet("color: #18181B; font-size: 14px; font-weight: 800;")
        tot.setAlignment(Qt.AlignmentFlag.AlignRight)
        bl.addWidget(tot)
        bil_btn = QPushButton("Manage Billing")
        bil_btn.setFixedHeight(36)
        bil_btn.setStyleSheet(f"""
            QPushButton {{ background: {accent}; color: #fff; border-radius: 8px; font-size: 13px; font-weight: 800; }}
            QPushButton:hover {{ background: #5A4BD6; }}
        """)
        bil_btn.clicked.connect(lambda: self.status_bar.showMessage("Billing portal opening...", 3000))
        bl.addWidget(bil_btn)
        il.addWidget(bil_card)
        scroll.setWidget(inner)
        return scroll

    def _settings_notifications_tab(self, accent: str, card_bg: str, radius: str) -> QWidget:
        scroll = self._base_settings_tab(accent, card_bg, radius)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 16, 0, 0)
        il.setSpacing(16)
        nc = self._settings_card(accent, card_bg, radius,
            "Notifications", "Configure how you receive alerts and updates.")
        nl = QVBoxLayout(nc)
        nl.setSpacing(12)
        for label, checked in [
            ("Email notifications for new leads", True),
            ("Email notifications for enrichment complete", True),
            ("Browser push notifications", False),
            ("Slack notifications", False),
        ]:
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.addWidget(QLabel(label))
            rl.addStretch()
            cb = QCheckBox()
            cb.setChecked(checked)
            cb.setStyleSheet(f"""
                QCheckBox::indicator {{ width: 18px; height: 18px; border: 2px solid #D4D4D8; border-radius: 5px; background: #fff; }}
                QCheckBox::indicator:checked {{ background: {accent}; border-color: {accent}; }}
            """)
            rl.addWidget(cb)
            nl.addWidget(row)
        il.addWidget(nc)
        scroll.setWidget(inner)
        return scroll

    def _settings_api_tab2(self, accent: str, card_bg: str, radius: str) -> QWidget:
        scroll = self._base_settings_tab(accent, card_bg, radius)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 16, 0, 0)
        il.setSpacing(16)

        api_card = self._settings_card(accent, card_bg, radius,
            "API & Webhooks", "Manage API keys and webhook endpoints.")
        apl = QVBoxLayout(api_card)
        apl.setSpacing(16)
        # API key
        key_row = QHBoxLayout()
        key_row.setSpacing(8)
        key_val = QLineEdit()
        key_val.setText("sk-proj-••••••••••••••••••••••••••")
        key_val.setReadOnly(True)
        key_val.setFixedHeight(36)
        key_val.setStyleSheet(self._input_style(accent))
        copy_btn = QPushButton("Copy")
        copy_btn.setFixedSize(70, 36)
        copy_btn.setStyleSheet(f"""
            QPushButton {{ background: {card_bg}; color: {accent}; border: 1.5px solid {accent}; border-radius: 8px; font-size: 12px; font-weight: 700; }}
            QPushButton:hover {{ background: {accent}; color: #fff; }}
        """)
        copy_btn.clicked.connect(lambda: self.status_bar.showMessage("API key copied!", 2000))
        key_row.addWidget(key_val, 1)
        key_row.addWidget(copy_btn)
        apl.addWidget(QLabel("API Key"))
        apl.addLayout(key_row)
        # Webhooks
        apl.addWidget(QLabel("Webhook URL"))
        wh_row = QHBoxLayout()
        wh_val = QLineEdit()
        wh_val.setPlaceholderText("https://your-server.com/webhook")
        wh_val.setFixedHeight(36)
        wh_val.setStyleSheet(self._input_style(accent))
        wh_add = QPushButton("Add Webhook")
        wh_add.setFixedSize(110, 36)
        wh_add.setStyleSheet(f"""
            QPushButton {{ background: {accent}; color: #fff; border-radius: 8px; font-size: 12px; font-weight: 700; }}
            QPushButton:hover {{ background: #5A4BD6; }}
        """)
        wh_add.clicked.connect(lambda: self.status_bar.showMessage("Webhook added", 3000))
        wh_row.addWidget(wh_val, 1)
        wh_row.addWidget(wh_add)
        apl.addLayout(wh_row)
        save_btn = QPushButton("Save Settings")
        save_btn.setFixedSize(130, 36)
        save_btn.setStyleSheet(f"""
            QPushButton {{ background: {accent}; color: #fff; border-radius: 8px; font-size: 13px; font-weight: 800; }}
            QPushButton:hover {{ background: #5A4BD6; }}
        """)
        save_btn.clicked.connect(lambda: self.status_bar.showMessage("API settings saved", 3000))
        apl.addWidget(save_btn)
        il.addWidget(api_card)
        scroll.setWidget(inner)
        return scroll

    def _settings_security_tab(self, accent: str, card_bg: str, radius: str) -> QWidget:
        scroll = self._base_settings_tab(accent, card_bg, radius)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 16, 0, 0)
        il.setSpacing(16)
        sc = self._settings_card(accent, card_bg, radius,
            "Security", "Manage your account security settings.")
        sl = QVBoxLayout(sc)
        sl.setSpacing(12)
        for label, sub in [
            ("Change Password", "Update your account password"),
            ("Two-Factor Authentication", "Add an extra layer of security"),
            ("Active Sessions", "Manage devices logged into your account"),
        ]:
            row = QWidget()
            row.setStyleSheet(f"background: #F7F8FA; border-radius: 8px; padding: 12px;")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            txt = QWidget()
            tt = QVBoxLayout(txt)
            tt.setContentsMargins(0, 0, 0, 0)
            tt.setSpacing(2)
            tt.addWidget(QLabel(label))
            sub_lbl = QLabel(sub)
            sub_lbl.setStyleSheet("color: #71717A; font-size: 11px;")
            tt.addWidget(sub_lbl)
            rl.addWidget(txt, 1)
            chev = QLabel("›")
            chev.setStyleSheet("color: #71717A; font-size: 18px; font-weight: 700;")
            rl.addWidget(chev)
            sl.addWidget(row)
        il.addWidget(sc)
        scroll.setWidget(inner)
        return scroll

    def _settings_preferences_tab(self, accent: str, card_bg: str, radius: str) -> QWidget:
        scroll = self._base_settings_tab(accent, card_bg, radius)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 16, 0, 0)
        il.setSpacing(16)
        pc = self._settings_card(accent, card_bg, radius,
            "Preferences", "Customize your app experience.")
        pl = QVBoxLayout(pc)
        pl.setSpacing(12)
        def make_pref_row(label: str, options: list, default: str):
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.addWidget(QLabel(label))
            rl.addStretch()
            cb = QComboBox()
            cb.addItems(options)
            cb.setCurrentText(default)
            cb.setFixedHeight(32)
            cb.setStyleSheet(self._input_style(accent))
            rl.addWidget(cb)
            return row
        pl.addWidget(make_pref_row("Date Format", ["MM/DD/YYYY", "DD/MM/YYYY", "YYYY-MM-DD"], "MM/DD/YYYY"))
        pl.addWidget(make_pref_row("Currency", ["USD ($)", "EUR (€)", "GBP (£)", "INR (₹)"], "USD ($)"))
        pl.addWidget(make_pref_row("Theme", ["Light", "Dark", "System"], "System"))
        il.addWidget(pc)
        scroll.setWidget(inner)
        return scroll

    # ── Old _on_tab_changed kept for compatibility ───────────────────────────
    # (Original method preserved below, new navigation uses _on_sidebar_changed)


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = MainWindow()
    w.show()
    sys.exit(app.exec())
