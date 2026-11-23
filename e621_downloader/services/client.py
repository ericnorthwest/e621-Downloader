"""Client for the e621.net API."""

from __future__ import annotations

import logging

import requests

from ..config import USER_AGENT

logger = logging.getLogger(__name__)


class E621Client:
    """HTTP client for e621.net REST API."""

    def __init__(
        self,
        user: str,
        key: str,
        proxy_url: str | None = None,
    ) -> None:
        self.user = user
        self.key = key
        self.proxies: dict[str, str | None] = {
            "http": proxy_url,
            "https": proxy_url,
        } if proxy_url else None
        self.headers = {"User-Agent": USER_AGENT}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fetch_all_posts(self, tags: str, limit_per_page: int = 320) -> list[dict]:
        """Fetch all posts matching *tags* with pagination.

        Returns an empty list on any error.
        """
        all_posts: list[dict] = []
        page = 1
        while True:
            url = (
                f"https://e621.net/posts.json"
                f"?tags={tags}&page={page}&limit={limit_per_page}"
            )
            try:
                logger.debug("Fetching page %d …", page)
                res = requests.get(
                    url,
                    headers=self.headers,
                    auth=(self.user, self.key),
                    proxies=self.proxies,
                    timeout=15,
                )
                if res.status_code == 200:
                    posts = res.json().get("posts", [])
                    if not posts:
                        break
                    all_posts.extend(posts)
                    page += 1
                else:
                    logger.warning("HTTP %d fetching page %d", res.status_code, page)
                    break
            except requests.exceptions.RequestException as exc:
                logger.error("Error fetching posts: %s", exc)
                break
        return all_posts

    def download_file(
        self,
        url: str,
        timeout: int = 30,
    ) -> tuple[bytes, str, str] | None:
        """Download a file and return ``(bytes, filename, content_type)``."""
        try:
            res = requests.get(
                url,
                headers=self.headers,
                proxies=self.proxies,
                stream=True,
                timeout=timeout,
            )
            if res.status_code == 200:
                file_data = bytearray()
                for chunk in res.iter_content(chunk_size=65536):
                    if chunk:
                        file_data.extend(chunk)
                filename = url.split("/")[-1].split("?")[0]
                content_type = res.headers.get(
                    "Content-Type", "application/octet-stream"
                )
                return bytes(file_data), filename, content_type
            logger.warning("HTTP %d downloading %s", res.status_code, url)
            return None
        except requests.exceptions.RequestException as exc:
            logger.error("Error downloading %s: %s", url, exc)
            return None

    def calculate_stats(
        self,
        tags: str,
        limit_per_page: int = 320,
    ) -> tuple[int, int]:
        """Return ``(total_count, total_file_size_bytes)`` for matching posts."""
        total_bytes = 0
        total_count = 0
        page = 1
        while True:
            url = (
                f"https://e621.net/posts.json"
                f"?tags={tags}&page={page}&limit={limit_per_page}"
            )
            try:
                res = requests.get(
                    url,
                    headers=self.headers,
                    auth=(self.user, self.key),
                    proxies=self.proxies,
                    timeout=15,
                )
                if res.status_code == 200:
                    posts = res.json().get("posts", [])
                    if not posts:
                        break
                    total_count += len(posts)
                    for p in posts:
                        total_bytes += p.get("file", {}).get("size", 0)
                    page += 1
                else:
                    raise requests.exceptions.HTTPError(f"HTTP {res.status_code}")
            except requests.exceptions.RequestException as exc:
                raise RuntimeError(str(exc)) from exc
        return total_count, total_bytes
