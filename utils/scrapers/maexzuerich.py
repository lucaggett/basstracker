"""maexzuerich.com event scraper (Zürich).

Mäx Zürich is a small techno/electronic venue near Hardbrücke. The /events
page renders all upcoming events into a single SSR page: each event has its
own ``h1`` title, an ``<a href="/events/<slug>">`` anchor inside a nearby
ancestor, and the date appears as plain text formatted ``Friday, 01.05.2026``
right before the title. We use the slug-anchor URL as the dedup key.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "maexzuerich"

_BASE = "https://www.maexzuerich.com"
_LISTING = _BASE + "/events"
_VENUE_NAME = "Mäx"
_VENUE_STREET = "Hohlstrasse 86"
_VENUE_CITY = "Zürich"
_VENUE_PLZ = "8004"
_VENUE_REGION = "ZH"

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    _event_cache.clear()
    html = fetch_url(_LISTING)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls: List[str] = []
    seen: set = set()
    for h1 in soup.find_all("h1"):
        data = _extract_event(h1)
        if data and data["url"] not in seen:
            seen.add(data["url"])
            _event_cache[data["url"]] = data
            urls.append(data["url"])
    logger.info("Maex Zürich: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    return _event_cache.get(url)


def _extract_event(h1) -> Optional[dict]:
    title = h1.get_text(" ", strip=True)
    if not title:
        return None

    # Walk up to find the event card and a slug anchor inside it.
    slug_href = None
    block = h1
    block_text = ""
    for _ in range(8):
        block = block.find_parent()
        if not block:
            break
        for a in block.find_all("a", href=True):
            href = a["href"]
            if href.startswith("/events/") and href != "/events" and href != "/events/":
                slug_href = href
                break
        if slug_href:
            block_text = block.get_text(" ", strip=True)
            break
    if not slug_href:
        return None

    iso_date = _parse_date(block_text)
    if not iso_date:
        return None
    try:
        if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
            return None
    except ValueError:
        return None

    description = ""
    parent = h1.find_parent()
    if parent:
        # Strip the date prefix and title from the surrounding text for a description.
        full = parent.get_text(" ", strip=True)
        cleaned = re.sub(r"^[A-Za-z]+,\s*\d{1,2}\.\d{1,2}\.\d{4}\s*", "", full)
        cleaned = cleaned.replace(title, "", 1).strip()
        # Drop trailing CTAs
        cleaned = re.sub(r"(Tickets|More info|Reservation)\b.*$", "", cleaned, flags=re.I).strip()
        description = cleaned

    ticket_url = ""
    if block:
        for a in block.find_all("a", href=True):
            href = a["href"]
            if any(t in href.lower() for t in ("ticketcorner", "petzi", "eventfrog", "ra.co")):
                ticket_url = href
                break

    url = _BASE + slug_href if slug_href.startswith("/") else slug_href
    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": "",
        "styles": "",
        "description": description[:2000],
        "start_date": iso_date,
        "end_date": iso_date,
        "doors_open": "",
        "start_time": "",
        "venue_name": _VENUE_NAME,
        "street_address": _VENUE_STREET,
        "city": _VENUE_CITY,
        "region": resolve_canton(_VENUE_REGION, _VENUE_CITY),
        "postal_code": _VENUE_PLZ,
        "ticket_price": "",
        "ticket_currency": "",
        "ticket_url": ticket_url,
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _parse_date(text: str) -> str:
    """Parse 'Friday, 01.05.2026' → '2026-05-01'."""
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text)
    if not m:
        return ""
    day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return ""
