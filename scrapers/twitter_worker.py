"""
TwitterWorker — QThread worker for scraping Twitter/X via twscrape.

Signals:
    progress(str)      — status messages displayed in status bar
    result_ready(dict) — emitted on success with counts
    error(str)        — emitted on failure with message
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from scraper_desktop import SupabaseClient

log = logging.getLogger("vquil")


class TwitterWorker(QThread):
    progress = Signal(str)
    result_ready = Signal(dict)
    error = Signal(str)

    def __init__(
        self,
        job_id: str,
        scrape_type: str,
        target: str,
        result_type: str = "Top",
        max_tweets: int = 100,
        accounts_file: str = "",
    ):
        super().__init__()
        self.job_id = job_id
        self.scrape_type = scrape_type
        self.target = target.strip()
        self.result_type = result_type
        self.max_tweets = max_tweets
        self.accounts_file = accounts_file
        self.db = SupabaseClient()
        self._cancelled = False

    def run(self):
        try:
            asyncio.run(self._scrape())
        except Exception as e:
            log.exception("[TWITTER] Unexpected error in worker")
            self.error.emit(f"Unexpected error: {e}")

    def cancel(self):
        self._cancelled = True

    async def _scrape(self):
        try:
            from twscrape import API
        except ImportError:
            self.error.emit("twscrape not installed. Run: pip install twscrape")
            return

        db_path = self.accounts_file or str(Path.home() / ".twscrape_accounts.db")
        self.progress.emit("Initializing Twitter API...")

        try:
            api = API(db_path)
        except Exception as e:
            self.error.emit(f"Failed to init API: {e}")
            return

        # Check if any accounts are available
        try:
            pool_info = api.pool
            if pool_info is None:
                self.error.emit("No Twitter accounts loaded. Add accounts in Sessions tab first.")
                return
        except Exception:
            pass

        tweets_found = 0
        users_found = 0

        try:
            if self.scrape_type == "search":
                tweets_found, users_found = await self._scrape_search(api)
            elif self.scrape_type == "user":
                tweets_found, users_found = await self._scrape_user(api)
            elif self.scrape_type == "followers":
                tweets_found, users_found = await self._scrape_followers(api)
            else:
                self.error.emit(f"Unknown scrape type: {self.scrape_type}")
                return
        except Exception as e:
            log.exception("[TWITTER] Scrape error")
            self.error.emit(f"Scrape error: {e}")
            return

        self.db.update(
            "twitter_scrape_jobs",
            {
                "status": "completed",
                "tweets_found": tweets_found,
                "users_found": users_found,
                "completed_at": datetime.now(timezone.utc).isoformat(),
            },
            f"id=eq.{self.job_id}",
        )

        self.progress.emit(f"Done — {tweets_found} tweets, {users_found} users")
        self.result_ready.emit({
            "job_id": self.job_id,
            "tweets_found": tweets_found,
            "users_found": users_found,
        })

    async def _scrape_search(self, api):
        product_map = {"Top": "Top", "Latest": "Latest", "Media": "Latest"}
        product = product_map.get(self.result_type, "Top")

        self.progress.emit(f"Searching Twitter: {self.target[:50]}...")
        count = 0

        async for tweet in api.search(self.target, limit=self.max_tweets):
            if self._cancelled:
                break

            count += 1
            self.progress.emit(f"  Tweet {count}/{self.max_tweets}: {tweet.rawContent[:40] if tweet.rawContent else ''}...")

            self.db.insert("twitter_posts", {
                "job_id": self.job_id,
                "tweet_id": str(tweet.id),
                "username": tweet.user.username if tweet.user else "",
                "user_display_name": tweet.user.displayname if tweet.user else "",
                "raw_content": tweet.rawContent or "",
                "likes": tweet.likeCount or 0,
                "retweets": tweet.retweetCount or 0,
                "replies": tweet.replyCount or 0,
                "views": tweet.viewCount or 0,
                "permalink": f"https://twitter.com/i/web/status/{tweet.id}",
                "created_at": datetime.fromtimestamp(
                    tweet.date.timestamp(), tz=timezone.utc
                ).isoformat() if tweet.date else None,
            })

        return count, 0

    async def _scrape_user(self, api):
        self.progress.emit(f"Fetching tweets from: {self.target}...")
        count = 0

        try:
            user = await api.user_by_login(self.target)
        except Exception as e:
            self.error.emit(f"User not found: {self.target} — {e}")
            return 0, 0

        # Save user profile
        self.db.insert("twitter_users", {
            "job_id": self.job_id,
            "twitter_id": str(user.id),
            "username": user.username or "",
            "display_name": user.displayname or "",
            "bio": user.description or "",
            "followers": user.followers or 0,
            "following": user.following or 0,
            "tweets_count": user.tweetsCount or 0,
            "verified": 1 if user.verified else 0,
            "description": user.description or "",
        })

        async for tweet in api.user_tweets(user.id, limit=self.max_tweets):
            if self._cancelled:
                break

            count += 1
            self.progress.emit(f"  Tweet {count}/{self.max_tweets}: {tweet.rawContent[:40] if tweet.rawContent else ''}...")

            self.db.insert("twitter_posts", {
                "job_id": self.job_id,
                "tweet_id": str(tweet.id),
                "username": tweet.user.username if tweet.user else "",
                "user_display_name": tweet.user.displayname if tweet.user else "",
                "raw_content": tweet.rawContent or "",
                "likes": tweet.likeCount or 0,
                "retweets": tweet.retweetCount or 0,
                "replies": tweet.replyCount or 0,
                "views": tweet.viewCount or 0,
                "permalink": f"https://twitter.com/i/web/status/{tweet.id}",
                "created_at": datetime.fromtimestamp(
                    tweet.date.timestamp(), tz=timezone.utc
                ).isoformat() if tweet.date else None,
            })

        return count, 1

    async def _scrape_followers(self, api):
        self.progress.emit(f"Fetching followers of: {self.target}...")
        count = 0

        try:
            user = await api.user_by_login(self.target)
        except Exception as e:
            self.error.emit(f"User not found: {self.target} — {e}")
            return 0, 0

        async for follower in api.followers(user.id, limit=self.max_tweets):
            if self._cancelled:
                break

            count += 1
            self.progress.emit(f"  Follower {count}/{self.max_tweets}: @{follower.username}...")

            self.db.insert("twitter_users", {
                "job_id": self.job_id,
                "twitter_id": str(follower.id),
                "username": follower.username or "",
                "display_name": follower.displayname or "",
                "bio": follower.description or "",
                "followers": follower.followers or 0,
                "following": follower.following or 0,
                "tweets_count": follower.tweetsCount or 0,
                "verified": 1 if follower.verified else 0,
                "description": follower.description or "",
            })

        return 0, count
