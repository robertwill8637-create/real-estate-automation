"""Shared HTTP layer. Every outbound request in the pipeline goes through
PoliteClient, which enforces the section 9 guardrails:

- robots.txt is fetched and honored per host; disallowed paths are never
  fetched and are reported via RobotsDisallowed.
- Hard rate limit: one request per `min_interval` seconds per host, single
  threaded by construction.
- Exponential backoff on 429 and 5xx.
- Honest User-Agent with contact info.
- Every raw response is cached to disk (cache/), and cache hits never touch
  the network. During development, run with offline=True to guarantee no
  live traffic.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
import urllib.robotparser
from pathlib import Path
from typing import Optional

import httpx

log = logging.getLogger(__name__)

CACHE_DIR = Path("cache")


class RobotsDisallowed(Exception):
    """The host's robots.txt disallows this path. Do not work around this —
    record it in docs/SOURCES.md and use the source manually instead."""


class OfflineCacheMiss(Exception):
    """offline=True and the response is not in the cache."""


def _cache_key(method: str, url: str, data: Optional[dict]) -> Path:
    payload = f"{method} {url} {json.dumps(data, sort_keys=True) if data else ''}"
    digest = hashlib.sha256(payload.encode()).hexdigest()[:24]
    return CACHE_DIR / f"{digest}.json"


class PoliteClient:
    def __init__(
        self,
        user_agent: str,
        min_interval: float = 2.5,
        offline: bool = False,
        cache_dir: Path | str = CACHE_DIR,
        timeout: float = 30.0,
        max_retries: int = 4,
    ):
        self.user_agent = user_agent
        self.min_interval = min_interval
        self.offline = offline
        self.cache_dir = Path(cache_dir)
        self.max_retries = max_retries
        self._last_request_at: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._client = httpx.Client(
            headers={"User-Agent": user_agent},
            timeout=timeout,
            follow_redirects=True,
        )

    # -- robots.txt ---------------------------------------------------------
    def _robots_for(self, url: str) -> urllib.robotparser.RobotFileParser:
        host = httpx.URL(url).host
        if host not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            robots_url = f"https://{host}/robots.txt"
            try:
                resp = self._raw_fetch("GET", robots_url, None, skip_robots=True)
                if resp is not None and resp[0] == 200:
                    rp.parse(resp[1].splitlines())
                else:
                    rp.parse([])  # 4xx/missing robots => everything allowed
            except OfflineCacheMiss:
                # Offline with no cached robots.txt: fail closed.
                rp.disallow_all = True
            self._robots[host] = rp
        return self._robots[host]

    def check_robots(self, url: str) -> bool:
        return self._robots_for(url).can_fetch(self.user_agent, url)

    # -- rate limiting ------------------------------------------------------
    def _throttle(self, url: str) -> None:
        host = httpx.URL(url).host
        elapsed = time.monotonic() - self._last_request_at.get(host, 0.0)
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last_request_at[host] = time.monotonic()

    # -- fetch with cache + backoff ----------------------------------------
    def _raw_fetch(
        self, method: str, url: str, data: Optional[dict], skip_robots: bool = False
    ) -> tuple[int, str]:
        cache_path = _cache_key(method, url, data)
        if cache_path.exists():
            cached = json.loads(cache_path.read_text())
            return cached["status"], cached["body"]
        if self.offline:
            raise OfflineCacheMiss(f"offline mode, not cached: {method} {url}")
        if not skip_robots and not self.check_robots(url):
            raise RobotsDisallowed(url)

        backoff = 2.0
        for attempt in range(self.max_retries + 1):
            self._throttle(url)
            try:
                resp = self._client.request(method, url, data=data)
            except httpx.TransportError as exc:
                if attempt == self.max_retries:
                    raise
                log.warning("transport error on %s (%s), retrying in %.0fs", url, exc, backoff)
                time.sleep(backoff)
                backoff *= 2
                continue
            if resp.status_code == 429 or resp.status_code >= 500:
                if attempt == self.max_retries:
                    break
                log.warning("HTTP %s on %s, retrying in %.0fs", resp.status_code, url, backoff)
                time.sleep(backoff)
                backoff *= 2
                continue
            break

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(
            json.dumps({"status": resp.status_code, "url": str(resp.url), "body": resp.text})
        )
        return resp.status_code, resp.text

    def get(self, url: str, params: Optional[dict] = None) -> str:
        if params:
            url = str(httpx.URL(url, params=params))
        status, body = self._raw_fetch("GET", url, None)
        if status != 200:
            raise httpx.HTTPStatusError(
                f"GET {url} -> {status}", request=None, response=None  # type: ignore[arg-type]
            )
        return body

    def post(self, url: str, data: dict) -> str:
        status, body = self._raw_fetch("POST", url, data)
        if status != 200:
            raise httpx.HTTPStatusError(
                f"POST {url} -> {status}", request=None, response=None  # type: ignore[arg-type]
            )
        return body

    def close(self) -> None:
        self._client.close()
