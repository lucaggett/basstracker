"""Shared HTTP + sitemap helpers used by every scraper plugin."""
from __future__ import annotations

import logging
import os
import random
import re
import time
from typing import List, Optional, Tuple

import requests

logger = logging.getLogger("scrapers")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    os.makedirs("logs", exist_ok=True)
    fh = logging.FileHandler("logs/scrape_events.log", mode="a", encoding="utf-8")
    fh.setFormatter(formatter)
    logger.addHandler(fh)
    sh = logging.StreamHandler()
    sh.setFormatter(formatter)
    logger.addHandler(sh)


REQUEST_DELAY_RANGE: Tuple[float, float] = (0.5, 1.5)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/117.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.5993.91 Safari/537.36",
]


def fetch_url(url: str, timeout: int = 30, max_retries: int = 3) -> Optional[str]:
    """GET *url* with random UA, request jitter, and 429/403 backoff."""
    headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept-Language": "en-US,en;q=0.9",
    }
    for attempt in range(max_retries):
        time.sleep(random.uniform(*REQUEST_DELAY_RANGE))
        logger.debug("Fetching %s (attempt %d/%d)", url, attempt + 1, max_retries)
        try:
            resp = requests.get(url, headers=headers, timeout=timeout)
        except requests.RequestException as e:
            logger.error("Request to %s failed: %s", url, e)
            continue
        if resp.status_code == 200:
            resp.encoding = resp.apparent_encoding
            return resp.text
        if resp.status_code in (403, 429):
            ra = resp.headers.get("Retry-After")
            wait = float(ra) if ra and ra.isdigit() else (attempt + 1) * 2.0
            logger.warning("HTTP %s for %s, waiting %.1fs", resp.status_code, url, wait)
            time.sleep(wait)
            continue
        logger.warning("Non-200 response for %s: %s", url, resp.status_code)
        return None
    logger.error("Failed to fetch %s after %d attempts", url, max_retries)
    return None


def fetch_json(url: str, timeout: int = 30) -> Optional[dict]:
    """GET a JSON endpoint and parse the response. Returns None on failure."""
    headers = {"User-Agent": random.choice(USER_AGENTS), "Accept": "application/json"}
    try:
        resp = requests.get(url, headers=headers, timeout=timeout)
    except requests.RequestException as e:
        logger.error("Request to %s failed: %s", url, e)
        return None
    if resp.status_code != 200:
        logger.warning("Non-200 response for %s: %s", url, resp.status_code)
        return None
    try:
        return resp.json()
    except ValueError as e:
        logger.error("Invalid JSON from %s: %s", url, e)
        return None


def get_sitemap_event_urls(sitemap_url: str, pattern: str) -> List[str]:
    """Walk a sitemap (recursing into sitemap-indexes) and return URLs matching *pattern*."""
    text = fetch_url(sitemap_url)
    if not text:
        return []
    sub = re.findall(r"<sitemap>\s*<loc>(.*?)</loc>", text)
    if sub:
        out: List[str] = []
        seen: set = set()
        for s in sub:
            for u in get_sitemap_event_urls(s.strip(), pattern):
                if u not in seen:
                    out.append(u)
                    seen.add(u)
        return out
    locs = re.findall(r"<loc>(.*?)</loc>", text)
    out, seen = [], set()
    for loc in locs:
        loc = loc.strip()
        if pattern in loc and loc not in seen:
            out.append(loc)
            seen.add(loc)
    return out
