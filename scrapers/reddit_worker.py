"""
RedditWorker — QThread worker for scraping Reddit via PRAW.

Signals:
    progress(str)      — status messages displayed in status bar
    result_ready(dict) — emitted on success with counts
    error(str)        — emitted on failure with message
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional

from PySide6.QtCore import QThread, Signal

from scraper_desktop import SupabaseClient

log = logging.getLogger("vquil")


class RedditWorker(QThread):
    progress = Signal(str)
    result_ready = Signal(dict)
    error = Signal(str)

    def __init__(
        self,
        job_id: str,
        scrape_type: str,
        target: str,
        sort_order: str = "hot",
        time_filter: str = "day",
        max_posts: int = 100,
        comment_depth: int = 1,
        client_id: str = "",
        client_secret: str = "",
        username: str = "",
        password: str = "",
        user_agent: str = "script:vquil_scraper:v1.0 (by /u/vquil_user)",
    ):
        super().__init__()
        self.job_id = job_id
        self.scrape_type = scrape_type
        self.target = target.strip()
        self.sort_order = sort_order
        self.time_filter = time_filter
        self.max_posts = max_posts
        self.comment_depth = comment_depth
        self.client_id = client_id
        self.client_secret = client_secret
        self.username = username
        self.password = password
        self.user_agent = user_agent
        self.db = SupabaseClient()
        self._cancelled = False
        self._comment_count = 0

    def run(self):
        try:
            asyncio.run(self._scrape())
        except Exception as e:
            log.exception("[REDDIT] Unexpected error in worker")
            self.error.emit(f"Unexpected error: {e}")

    def cancel(self):
        self._cancelled = True

    async def _scrape(self):
        try:
            import asyncpraw
        except ImportError:
            self.error.emit("asyncpraw not installed. Run: pip install asyncpraw")
            return

        self.progress.emit("Connecting to Reddit...")
        try:
            reddit = asyncpraw.Reddit(
                client_id=self.client_id,
                client_secret=self.client_secret,
                username=self.username,
                password=self.password,
                user_agent=self.user_agent,
            )
        except Exception as e:
            self.error.emit(f"Reddit auth failed: {e}")
            return

        posts_found = 0
        comments_found = 0

        try:
            if self.scrape_type == "subreddit":
                posts_found, comments_found = await self._scrape_subreddit(reddit)
            elif self.scrape_type == "user":
                posts_found, comments_found = await self._scrape_user(reddit)
            elif self.scrape_type == "search":
                posts_found, comments_found = await self._scrape_search(reddit)
            elif self.scrape_type == "post_url":
                posts_found, comments_found = await self._scrape_post_url(reddit)
            else:
                self.error.emit(f"Unknown scrape type: {self.scrape_type}")
                return
        except Exception as e:
            log.exception("[REDDIT] Scrape error")
            self.error.emit(f"Scrape error: {e}")
            return
        finally:
            await reddit.close()

        self.db.update(
            "reddit_scrape_jobs",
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

    async def _scrape_subreddit(self, reddit):
        subreddit = await reddit.subreddit(self.target)
        posts_found = 0
        comments_found = 0

        sort_map = {
            "hot": subreddit.hot,
            "new": subreddit.new,
            "top": getattr(subreddit, "top", subreddit.hot),
        }
        sorter = sort_map.get(self.sort_order, subreddit.hot)
        tf = self.time_filter

        self.progress.emit(f"Scraping r/{self.target} ({self.sort_order})...")
        count = 0
        async for submission in sorter(limit=self.max_posts, time_filter=tf):
            if self._cancelled:
                break
            count += 1
            self.progress.emit(f"  Post {count}/{self.max_posts}: {submission.title[:40]}...")

            post_record = self.db.insert("reddit_posts", {
                "job_id": self.job_id,
                "subreddit": f"r/{self.target}",
                "author": str(submission.author) if submission.author else "[deleted]",
                "title": submission.title or "",
                "selftext": submission.selftext or "",
                "score": submission.score or 0,
                "num_comments": submission.num_comments or 0,
                "permalink": f"https://reddit.com{submission.permalink}",
                "url": submission.url or "",
                "created_utc": datetime.fromtimestamp(
                    submission.created_utc, tz=timezone.utc
                ).isoformat() if submission.created_utc else None,
            })
            posts_found += 1

            self._comment_count = 0
            comment_count = await self._scrape_comments_recursive(
                submission, self.job_id, post_record["id"], self.comment_depth
            )
            comments_found += comment_count

        return posts_found, comments_found

    async def _scrape_user(self, reddit):
        user = await reddit.redditor(self.target)
        posts_found = 0
        comments_found = 0

        self.progress.emit(f"Scraping u/{self.target}...")
        count = 0
        async for submission in user.submissions.hot(limit=self.max_posts):
            if self._cancelled:
                break
            count += 1
            self.progress.emit(f"  Post {count}/{self.max_posts}: {submission.title[:40]}...")

            post_record = self.db.insert("reddit_posts", {
                "job_id": self.job_id,
                "subreddit": f"r/{submission.subreddit}",
                "author": self.target,
                "title": submission.title or "",
                "selftext": submission.selftext or "",
                "score": submission.score or 0,
                "num_comments": submission.num_comments or 0,
                "permalink": f"https://reddit.com{submission.permalink}",
                "url": submission.url or "",
                "created_utc": datetime.fromtimestamp(
                    submission.created_utc, tz=timezone.utc
                ).isoformat() if submission.created_utc else None,
            })
            posts_found += 1

            self._comment_count = 0
            comment_count = await self._scrape_comments_recursive(
                submission, self.job_id, post_record["id"], self.comment_depth
            )
            comments_found += comment_count

        return posts_found, comments_found

    async def _scrape_search(self, reddit):
        posts_found = 0
        comments_found = 0

        self.progress.emit(f"Searching Reddit for: {self.target[:50]}...")
        count = 0
        async for submission in reddit.subreddit("all").search(
            self.target, sort=self.sort_order, time_filter=self.time_filter, limit=self.max_posts
        ):
            if self._cancelled:
                break
            count += 1
            self.progress.emit(f"  Result {count}/{self.max_posts}: {submission.title[:40]}...")

            post_record = self.db.insert("reddit_posts", {
                "job_id": self.job_id,
                "subreddit": f"r/{submission.subreddit}",
                "author": str(submission.author) if submission.author else "[deleted]",
                "title": submission.title or "",
                "selftext": submission.selftext or "",
                "score": submission.score or 0,
                "num_comments": submission.num_comments or 0,
                "permalink": f"https://reddit.com{submission.permalink}",
                "url": submission.url or "",
                "created_utc": datetime.fromtimestamp(
                    submission.created_utc, tz=timezone.utc
                ).isoformat() if submission.created_utc else None,
            })
            posts_found += 1

        return posts_found, comments_found

    async def _scrape_post_url(self, reddit):
        """Scrape a single post by URL and all its comments."""
        posts_found = 0
        comments_found = 0

        self.progress.emit(f"Fetching post: {self.target[:60]}...")
        submission = await reddit.submission(url=self.target)
        await submission.load()

        self.progress.emit(f"  Title: {submission.title[:60]}")

        post_record = self.db.insert("reddit_posts", {
            "job_id": self.job_id,
            "subreddit": f"r/{submission.subreddit}",
            "author": str(submission.author) if submission.author else "[deleted]",
            "title": submission.title or "",
            "selftext": submission.selftext or "",
            "score": submission.score or 0,
            "num_comments": submission.num_comments or 0,
            "permalink": f"https://reddit.com{submission.permalink}",
            "url": submission.url or "",
            "created_utc": datetime.fromtimestamp(
                submission.created_utc, tz=timezone.utc
            ).isoformat() if submission.created_utc else None,
        })
        posts_found += 1

        self._comment_count = 0
        comment_count = await self._scrape_comments_recursive(
            submission, self.job_id, post_record["id"], self.comment_depth
        )
        comments_found += comment_count

        return posts_found, comments_found

    async def _scrape_comments_recursive(
        self,
        submission,
        job_id: str,
        post_id: str,
        depth: int,
        parent_comment_id: Optional[str] = None,
    ):
        """
        Recursively scrape comments up to `depth` levels deep.

        Args:
            submission: PRAW Submission object
            job_id: UUID of the scrape job
            post_id: UUID of the post record in DB
            depth: Number of levels to recurse (1 = top-level only)
            parent_comment_id: UUID of the parent comment in DB (for nested saves)
        """
        count = 0
        try:
            await submission.load()
            await submission.comments.replace_more(limit=None)
        except Exception as e:
            log.warning("[REDDIT] Failed to load comments: %s", e)
            return 0

        for comment in submission.comments:
            if self._cancelled or (self._comment_count >= self.max_posts and self.max_posts > 0):
                break
            if isinstance(comment, asyncpraw.models.Comment):
                comment_record = self.db.insert("reddit_comments", {
                    "job_id": job_id,
                    "post_id": post_id,
                    "parent_comment_id": parent_comment_id,
                    "author": str(comment.author) if comment.author else "[deleted]",
                    "body": comment.body or "",
                    "score": comment.score or 0,
                    "permalink": f"https://reddit.com{comment.permalink}",
                    "created_utc": datetime.fromtimestamp(
                        comment.created_utc, tz=timezone.utc
                    ).isoformat() if comment.created_utc else None,
                })
                self._comment_count += 1
                count += 1

                if depth > 1 and comment.replies:
                    child_count = await self._scrape_comments_recursive(
                        comment.replies, job_id, post_id, depth - 1, comment_record["id"]
                    )
                    count += child_count

        return count
