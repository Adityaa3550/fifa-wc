"""Download pages politely and keep the raw HTML.

Every page is stored compressed with a small JSON file saying where and when it
came from, so parsers can be re-run without touching the website again.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import logging
import os
import random
import re
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.robotparser import RobotFileParser

import requests

log = logging.getLogger("scraper.fetch")
RETRY_STATUS = {429, 500, 502, 503, 504}


class FetchError(Exception):
    """The page could not be fetched. Callers report it and never fill the gap."""


@dataclass(frozen=True)
class Page:
    url: str
    html: str
    scraped_at: str
    revision_id: str | None
    from_cache: bool


def wiki_url(path: str) -> str:
    return "https://en.wikipedia.org/wiki/" + quote(path, safe="_(),:%'")


def cache_paths(cache: Path, url: str) -> tuple[Path, Path]:
    """Where a page and its details are kept: (html, json)."""
    name = re.sub(r"[^A-Za-z0-9]+", "_", urlsplit(url).path.split("/")[-1])[:80]
    key = f"{name}-{hashlib.sha256(url.encode()).hexdigest()[:10]}"
    return cache / f"{key}.html.gz", cache / f"{key}.json"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _write_atomic(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


@contextmanager
def single_instance(lock_path: Path):
    """Stop two scrapers running at once, which would break the rate limit."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(lock_path, "a+")
    try:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Another scrape is already running.") from exc
        yield
    finally:
        handle.close()  # closing releases the lock


class Fetcher:
    def __init__(self, config: dict, cache_dir: Path, session=None,
                 sleep=time.sleep, clock=time.monotonic, offline: bool = False):
        if config["min_interval_seconds"] < 1.0:
            raise ValueError("min_interval_seconds must be at least 1.0")
        self.cfg = config
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": config["user_agent"],
                                     "Accept-Encoding": "gzip"})
        self.sleep, self.clock, self.offline = sleep, clock, offline
        self._last_request: float | None = None
        self._robots: dict[str, RobotFileParser] = {}
        self.downloads = 0

    # ---- public -----------------------------------------------------------
    def get(self, url: str, max_age: timedelta | None = None) -> Page:
        """Return the page, using the cache unless it is older than max_age."""
        cached = self._read_cache(url)
        if cached and (self.offline or max_age is None
                       or _now() - datetime.fromisoformat(cached.scraped_at) < max_age):
            log.info("cache  %s", url)
            return cached
        if self.offline:
            raise FetchError(f"not in cache (offline): {url}")
        self._check_allowed(url)
        response = self._request(url)
        self._check_allowed(response.url)  # a redirect must obey the same rules
        response.encoding = "utf-8"
        return self._store(url, response.text)

    # ---- rules ------------------------------------------------------------
    def _check_allowed(self, url: str) -> None:
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc not in self.cfg["allowed_hosts"]:
            raise FetchError(f"host is not on the allowed list: {url}")
        if parts.netloc not in self._robots:
            self._robots[parts.netloc] = self._load_robots(parts.netloc)
        if not self._robots[parts.netloc].can_fetch(self.cfg["user_agent"], url):
            raise FetchError(f"robots.txt disallows: {url}")

    def _load_robots(self, host: str) -> RobotFileParser:
        # If robots.txt cannot be read, _request raises and nothing is scraped.
        response = self._request(f"https://{host}/robots.txt")
        parser = RobotFileParser()
        parser.parse(response.content.decode("utf-8-sig").splitlines())
        return parser

    # ---- network ----------------------------------------------------------
    def _wait_for_slot(self) -> None:
        if self._last_request is not None:
            wait = self.cfg["min_interval_seconds"] - (self.clock() - self._last_request)
            if wait > 0:
                self.sleep(wait)
        self._last_request = self.clock()

    def _request(self, url: str):
        attempts = self.cfg["max_attempts"]
        reason = ""
        for attempt in range(1, attempts + 1):
            self._wait_for_slot()
            retry_after = None
            try:
                response = self.session.get(url, timeout=self.cfg["timeout_seconds"])
                if response.status_code == 200:
                    self.downloads += 1
                    log.info("200    %s", url)
                    return response
                reason = f"HTTP {response.status_code}"
                if response.status_code not in RETRY_STATUS:
                    break  # 403 and 404 are answers, not glitches: do not push
                retry_after = _retry_after(response.headers.get("Retry-After"))
            except requests.RequestException as exc:
                reason = type(exc).__name__
            if attempt < attempts:
                delay = min(self.cfg["backoff_base_seconds"] * 2 ** (attempt - 1),
                            self.cfg["backoff_max_seconds"]) + random.uniform(0, 1)
                delay = max(delay, retry_after or 0)
                log.warning("%s, retry %d/%d in %.0fs: %s",
                            reason, attempt, attempts - 1, delay, url)
                self.sleep(delay)
        log.error("FAILED %s: %s", reason, url)
        raise FetchError(f"{reason}: {url}")

    # ---- cache ------------------------------------------------------------
    def _paths(self, url: str) -> tuple[Path, Path]:
        return cache_paths(self.cache, url)

    def _read_cache(self, url: str) -> Page | None:
        html_path, meta_path = self._paths(url)
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            data = gzip.decompress(html_path.read_bytes())
        except (FileNotFoundError, OSError, EOFError, ValueError):
            return None
        if hashlib.sha256(data).hexdigest() != meta["sha256"]:
            log.warning("cache file is damaged, fetching again: %s", url)
            return None
        return Page(url, data.decode("utf-8"), meta["scraped_at"], meta["revision_id"], True)

    def _store(self, url: str, html: str) -> Page:
        html_path, meta_path = self._paths(url)
        match = re.search(r'"wgRevisionId":(\d+)', html)
        page = Page(url, html, _now().isoformat(timespec="seconds"),
                    match.group(1) if match else None, False)
        data = html.encode("utf-8")
        _write_atomic(html_path, gzip.compress(data))
        _write_atomic(meta_path, json.dumps({
            "url": url, "scraped_at": page.scraped_at, "revision_id": page.revision_id,
            "sha256": hashlib.sha256(data).hexdigest()}, indent=2).encode())
        return page


def _retry_after(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        try:
            return max(0.0, (parsedate_to_datetime(value) - _now()).total_seconds())
        except (TypeError, ValueError):
            return None
