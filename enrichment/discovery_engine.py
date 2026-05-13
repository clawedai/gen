"""Discovery Engine — BFS graph traversal for Instagram and LinkedIn."""
from __future__ import annotations
import time
import logging
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum

log = logging.getLogger("vquil")


class NodeType(Enum):
    PROFILE = "profile"
    POST = "post"
    COMMENT = "comment"
    LINK = "link"
    TAGGED_ACCOUNT = "tagged_account"


@dataclass
class DiscoveryNode:
    node_id: str
    node_type: NodeType
    url: str
    platform: str  # instagram | linkedin
    raw_text: str = ""
    children: list[str] = field(default_factory=list)
    depth: int = 0
    visited: bool = False


class DiscoveryEngine:
    """
    BFS graph traversal that simultaneously discovers nodes on Instagram and LinkedIn.
    Returns a dict of node_id -> DiscoveryNode after the loop exhausts.
    """

    def __init__(
        self,
        cookies: dict | None = None,
        max_depth: int = 3,
        max_nodes_per_platform: int = 100,
        vpn: bool = False,
    ):
        self.cookies = cookies
        self.max_depth = max_depth
        self.max_nodes = max_nodes_per_platform
        self.vpn = vpn
        self.nodes: dict[str, DiscoveryNode] = {}
        self.seen_urls: set[str] = set()
        self._post_cache: dict[str, object] = {}  # shortcode -> instaloader Post object

    def _normalize(self, url: str) -> str:
        return url.strip().rstrip("/")

    def _already_seen(self, url: str) -> bool:
        norm = self._normalize(url)
        if norm in self.seen_urls:
            return True
        self.seen_urls.add(norm)
        return False

    def _add_node(self, url: str, node_type: NodeType, platform: str, depth: int) -> str:
        if not url or self._already_seen(url):
            return ""
        node_id = f"{platform}:{node_type.value}:{len(self.nodes)}"
        node = DiscoveryNode(node_id=node_id, node_type=node_type, url=url, platform=platform, depth=depth)
        self.nodes[node_id] = node
        return node_id

    def _discover_instagram(self, profile_url: str, depth: int = 0) -> list[str]:
        """Discover IG nodes from a profile URL using instaloader."""
        child_ids = []
        if not profile_url:
            return child_ids

        try:
            from urllib.parse import urlparse
            import instaloader

            # Extract username from URL
            parsed = urlparse(profile_url)
            username = parsed.path.strip("/").split("/")[0]
            if not username or username in ("", "p", "reels", "explore", "accounts"):
                return child_ids

            # Create instaloader instance with session
            L = instaloader.Instaloader()
            if self.cookies:
                L.context.load_session("vquil_enrich", self.cookies)

            try:
                profile = instaloader.Profile.from_username(L.context, username)
            except Exception:
                return child_ids

            # Set bio text on the profile node so Extractor can use it
            profile_nid = None
            for nid, node in self.nodes.items():
                if node.url == profile_url:
                    self.nodes[nid].raw_text = profile.biography or ""
                    profile_nid = nid
                    break

            # Queue external URL as a LINK node for S4
            # LINK nodes are leaf nodes: add directly, record edge, mark visited (no BFS traversal).
            if profile.external_url:
                ext_id = self._add_node(profile.external_url, NodeType.LINK, "instagram", depth + 1)
                if ext_id and profile_nid:
                    self.nodes[profile_nid].children.append(ext_id)
                    self.nodes[ext_id].visited = True

            # Add tagged accounts
            try:
                for tag in profile.get_tagged_posts(limit=5):
                    tag_url = f"https://instagram.com/p/{tag.shortcode}/"
                    child_ids.append(tag_url)
            except Exception:
                pass

            # Add recent posts (up to 3) — caption extraction deferred to _discover_post
            try:
                for i, post in enumerate(profile.get_posts()):
                    if i >= 3:
                        break
                    post_url = f"https://instagram.com/p/{post.shortcode}/"
                    child_ids.append(post_url)
                    self._post_cache[post.shortcode] = post
            except Exception:
                pass

            time.sleep(1)  # Be polite
        except Exception as e:
            log.warning("[DISCOVERY] IG discovery failed for %s: %s", profile_url, e)

        return child_ids

    def _discover_post(self, node: DiscoveryNode, depth: int) -> list[str]:
        """S2: Extract @handles and external links from a post's caption (S2 waterfall stage)."""
        import re
        from urllib.parse import urlparse

        child_ids = []
        # Shortcode is the last path segment of the post URL
        shortcode = urlparse(node.url).path.strip("/").split("/")[-1]
        post = self._post_cache.get(shortcode)
        if not post:
            return child_ids

        caption = getattr(post, "caption", "") or ""

        # External links from caption → S4
        links = re.findall(r"https?://[^\s<>\"{}|\\^`\[\]]+", caption)
        for link in links[:2]:
            if "instagram.com" not in link:
                child_ids.append(link)

        # @handles from caption → S5 (TAGGED_ACCOUNT nodes)
        handles = re.findall(r"@([a-zA-Z0-9._]+)", caption)
        for handle in handles[:5]:
            handle_url = f"https://instagram.com/{handle}/"
            handle_id = self._add_node(handle_url, NodeType.TAGGED_ACCOUNT, "instagram", depth)
            if handle_id:
                # Record edge: post -> handle
                self.nodes[node.node_id].children.append(handle_id)
                child_ids.append(handle_id)

        return child_ids

    def _discover_linkedin(self, profile_url: str, depth: int = 0) -> list[str]:
        """Discover LI nodes from a profile URL using Playwright."""
        child_ids = []
        if not profile_url:
            return child_ids

        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            log.warning("[DISCOVERY] Playwright not installed")
            return child_ids

        try:
            with sync_playwright() as p:
                browser_args = ["--no-sandbox", "--disable-setuid-sandbox"]
                if self.vpn:
                    browser_args.append(f"--proxy-server={self.vpn}")

                browser = p.chromium.launch(
                    headless=True,
                    args=browser_args,
                )

                context = browser.contexts[0] if browser.contexts else browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                )

                # Set cookies if available
                if self.cookies:
                    li_at = self.cookies.get("li_at", "")
                    if li_at:
                        context.add_cookies([{
                            "name": "li_at",
                            "value": li_at,
                            "domain": ".linkedin.com",
                            "path": "/",
                        }])

                page = context.new_page()

                try:
                    page.goto(profile_url, timeout=15000, wait_until="domcontentloaded")
                    page.wait_for_timeout(2000)

                    # Scroll to load more content
                    page.evaluate("window.scrollBy(0, 500)")
                    page.wait_for_timeout(1000)

                    # Extract post URLs from profile activity
                    post_links = page.query_selector_all('a[href*="/posts/"]')
                    for link in post_links[:5]:
                        href = link.get_attribute("href")
                        if href:
                            full_url = href if href.startswith("http") else f"https://www.linkedin.com{href}"
                            if full_url not in child_ids:
                                child_ids.append(full_url)

                    # Extract any external links
                    all_links = page.query_selector_all("a[href]")
                    for link in all_links:
                        href = link.get_attribute("href") or ""
                        if href.startswith("http") and "linkedin.com" not in href:
                            child_ids.append(href)

                    time.sleep(1)
                finally:
                    page.close()
                browser.close()

        except Exception as e:
            log.warning("[DISCOVERY] LI discovery failed for %s: %s", profile_url, e)

        return child_ids

    def _discover_tagged_account(self, url: str, platform: str, depth: int) -> list[str]:
        """Resolve a TAGGED_ACCOUNT URL to a profile and discover it (S5 waterfall stage)."""
        if not url:
            return []
        norm = self._normalize(url)
        if norm in self.seen_urls:
            return []  # Already scraped
        # Route by actual URL domain, not stored platform
        if "instagram.com" in url:
            return self._discover_instagram(url, depth)
        elif "linkedin.com" in url:
            return self._discover_linkedin(url, depth)
        else:
            # Default to IG discovery for unknown domains
            return self._discover_instagram(url, depth)

    def _discover_external_link(self, url: str, depth: int) -> list[str]:
        """Visit an external URL (S4), extract LI/IG profile URLs, return children."""
        child_ids = []
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            log.warning("[DISCOVERY] Playwright not installed")
            return child_ids

        try:
            with sync_playwright() as p:
                browser_args = ["--no-sandbox", "--disable-setuid-sandbox"]
                if self.vpn:
                    browser_args.append(f"--proxy-server={self.vpn}")

                browser = p.chromium.launch(headless=True, args=browser_args)
                context = browser.contexts[0] if browser.contexts else browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                )

                page = context.new_page()
                try:
                    page.goto(url, timeout=15000, wait_until="domcontentloaded")
                    page.wait_for_timeout(2000)

                    # Extract LinkedIn profile URLs
                    li_links = page.query_selector_all('a[href*="linkedin.com/in/"]')
                    for link in li_links[:5]:
                        href = link.get_attribute("href")
                        if href:
                            full_url = href if href.startswith("http") else f"https://www.linkedin.com{href}"
                            nid = self._add_node(full_url, NodeType.PROFILE, "linkedin", depth + 1)
                            if nid:
                                child_ids.append(nid)

                    # Extract Instagram profile URLs
                    ig_links = page.query_selector_all('a[href*="instagram.com/"]')
                    for link in ig_links[:5]:
                        href = link.get_attribute("href")
                        if href and "instagram.com/p/" not in href and "instagram.com/reel/" not in href:
                            full_url = href if href.startswith("http") else f"https://www.instagram.com{href}"
                            nid = self._add_node(full_url, NodeType.PROFILE, "instagram", depth + 1)
                            if nid:
                                child_ids.append(nid)

                    time.sleep(1)
                finally:
                    page.close()
                browser.close()

        except Exception as e:
            log.warning("[DISCOVERY] External link discovery failed for %s: %s", url, e)

        return child_ids

    def run(self, ig_profile_url: str = "", li_profile_url: str = "") -> dict[str, DiscoveryNode]:
        """
        Run BFS discovery loop until no new nodes are found.
        Returns dict of all discovered nodes.
        """
        if ig_profile_url:
            self._add_node(ig_profile_url, NodeType.PROFILE, "instagram", 0)
        if li_profile_url:
            self._add_node(li_profile_url, NodeType.PROFILE, "linkedin", 0)

        queue = list(self.nodes.keys())
        while queue:
            node_id = queue.pop(0)
            node = self.nodes[node_id]

            if node.visited or node.depth >= self.max_depth:
                continue
            if len(self.nodes) >= self.max_nodes * 2:
                log.warning("[DISCOVERY] Max nodes reached: %d", len(self.nodes))
                break

            node.visited = True
            log.info("[DISCOVERY] Visiting %s | depth=%d", node_id, node.depth)

            if node.node_type == NodeType.TAGGED_ACCOUNT:
                children = self._discover_tagged_account(node.url, node.platform, node.depth + 1)
            elif node.node_type == NodeType.POST:
                children = self._discover_post(node, node.depth + 1)
            elif node.platform == "instagram":
                children = self._discover_instagram(node.url, node.depth + 1)
            elif node.platform == "linkedin":
                children = self._discover_linkedin(node.url, node.depth + 1)
            else:
                children = []

            for child in children:
                # If child is already a node_id (already added), record the edge and skip.
                if child in self.nodes:
                    self.nodes[node_id].children.append(child)
                    continue
                child_type = self._infer_type(child)
                child_id = self._add_node(child, child_type, node.platform, node.depth + 1)
                if child_id:
                    queue.append(child_id)
                    self.nodes[node_id].children.append(child_id)

        log.info("[DISCOVERY] Done. Total nodes: %d", len(self.nodes))
        return self.nodes

    def _infer_type(self, url: str) -> NodeType:
        if "instagram.com/p/" in url or "reel" in url:
            return NodeType.POST
        elif "/comments/" in url:
            return NodeType.COMMENT
        elif "linkedin.com/posts/" in url:
            return NodeType.POST
        return NodeType.PROFILE
