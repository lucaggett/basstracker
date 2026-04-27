"""ubwg.ch event scraper.

UBWG runs WordPress with The Events Calendar (Tribe Events) plugin, which
exposes a public REST API at ``/wp-json/tribe/events/v1/events``. We hit the
list endpoint once per scrape (paginated) — much cheaper and more reliable
than scraping the storefront HTML, which is mostly editorial blog posts.

The list response embeds full event detail (title, dates, venue, description,
ticket URL), so we cache it by canonical URL and serve :func:`parse_event`
from that cache. If the cache is cold (e.g. ``parse_event`` is called without
a prior ``get_event_urls`` call) we fall back to a per-event lookup by ID
parsed from the URL slug.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_json, logger

SOURCE = "ubwg"

_API_LIST = "https://ubwg.ch/wp-json/tribe/events/v1/events"
_PER_PAGE = 50

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    """Page through the Tribe Events list endpoint, populate the cache, return URLs."""
    _event_cache.clear()
    page = 1
    today = date.today().isoformat()
    while True:
        url = f"{_API_LIST}?page={page}&per_page={_PER_PAGE}&start_date={today}"
        data = fetch_json(url)
        if not data:
            break
        events = data.get("events") or []
        for ev in events:
            ev_url = ev.get("url")
            if ev_url:
                _event_cache[ev_url] = ev
        if len(events) < _PER_PAGE:
            break
        page += 1
        if page > 40:  # 2000 events is a generous cap
            logger.warning("UBWG pagination cap hit at page %d", page)
            break
    logger.info("UBWG: fetched %d upcoming events", len(_event_cache))
    return list(_event_cache.keys())


def parse_event(url: str) -> Optional[Dict[str, str]]:
    raw = _event_cache.get(url) or _refetch_by_url(url)
    if not raw:
        logger.error("UBWG event not in cache and refetch failed: %s", url)
        return None
    return _to_scraped(raw)


def _refetch_by_url(url: str) -> Optional[dict]:
    """Last-resort: pull a single event by exact URL match via the list API."""
    m = re.search(r"/event/([^/]+)/?", url)
    if not m:
        return None
    slug = m.group(1)
    data = fetch_json(f"{_API_LIST}?per_page=1&search={slug}")
    if not data:
        return None
    for ev in data.get("events") or []:
        if ev.get("url") == url or ev.get("slug") == slug:
            return ev
    return None


def _to_scraped(ev: dict) -> Dict[str, str]:
    start_dt = _parse_dt(ev.get("start_date"))
    end_dt = _parse_dt(ev.get("end_date")) or start_dt
    venue = ev.get("venue") if isinstance(ev.get("venue"), dict) else {}
    organizers = ev.get("organizer") if isinstance(ev.get("organizer"), list) else []
    organizer_names = [o.get("organizer") for o in organizers if isinstance(o, dict) and o.get("organizer")]

    description_html = ev.get("description") or ""
    description_text = _html_to_text(description_html)

    cost = (ev.get("cost") or "").strip()
    currency = ""
    if cost:
        currency = "CHF" if "chf" in cost.lower() else ""
        # Strip currency symbols, keep the numeric portion
        m = re.search(r"([0-9]+(?:[.,][0-9]+)?)", cost)
        cost = m.group(1).replace(",", ".") if m else cost

    raw_city = (venue or {}).get("city") or ""

    return {
        "source": SOURCE,
        "url": ev.get("url") or "",
        "title": ev.get("title") or "",
        "performers": "",
        "styles": _extract_styles(ev),
        "description": description_text,
        "start_date": start_dt.strftime("%Y-%m-%d") if start_dt else "",
        "end_date": end_dt.strftime("%Y-%m-%d") if end_dt else "",
        "doors_open": "",
        "start_time": start_dt.strftime("%H:%M") if start_dt else "",
        "venue_name": (venue or {}).get("venue") or "",
        "street_address": (venue or {}).get("address") or "",
        "city": raw_city,
        "region": resolve_canton("", raw_city),
        "postal_code": (venue or {}).get("zip") or "",
        "ticket_price": cost,
        "ticket_currency": currency,
        "ticket_url": ev.get("website") or "",
        "organizer": ", ".join(organizer_names),
        "event_status": "EventScheduled",
    }


def _parse_dt(value) -> Optional[datetime]:
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def _html_to_text(html: str) -> str:
    if not html:
        return ""
    text = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def _extract_styles(ev: dict) -> str:
    """Combine taxonomy-style hints from categories and tags. Drops city-only categories."""
    bits: List[str] = []
    seen: set = set()
    # Tags first — these tend to be genre-flavoured
    for t in ev.get("tags") or []:
        name = (t or {}).get("name") if isinstance(t, dict) else None
        if name and name.lower() not in seen:
            bits.append(name)
            seen.add(name.lower())
    for c in ev.get("categories") or []:
        name = (c or {}).get("name") if isinstance(c, dict) else None
        if not name:
            continue
        # Skip pure-location categories (Zürich, Bern, Basel, ...)
        low = name.lower()
        if low in {"zürich", "zurich", "bern", "basel", "luzern", "geneva", "lausanne", "winterthur"}:
            continue
        if low not in seen:
            bits.append(name)
            seen.add(low)
    return ", ".join(bits)
