"""plaza-zurich.ch event scraper (Zürich).

Plaza Zürich lists events at /nu/events/event_list/ as li.nu-event items
inside ul#nu-elist. Each item carries a data-nu-edate attribute with a
full ISO datetime, eliminating the need for date inference. Add-to-calendar
links expose structured cal metadata (title, start, location, description).
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "plaza"

_BASE = "https://www.plaza-zurich.ch"
_LISTING = _BASE + "/nu/events/event_list/"
_VENUE_NAME = "Plaza Zürich"
_VENUE_STREET = "Badenerstrasse 109"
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
    today = date.today()
    urls: List[str] = []
    seen: set = set()

    for li in soup.find_all("li", class_=lambda c: c and "nu-event" in c):
        data = _extract_item(li, today)
        if data and data["url"] not in seen:
            seen.add(data["url"])
            _event_cache[data["url"]] = data
            urls.append(data["url"])

    logger.info("Plaza: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    return _event_cache.get(url)


def _extract_item(li, today: date) -> Optional[dict]:
    # Full datetime from data attribute: "2026-04-28 19:00:00"
    edate = li.get("data-nu-edate", "").strip()
    iso_date, start_time = _parse_edate(edate)
    if not iso_date:
        return None
    try:
        if datetime.strptime(iso_date, "%Y-%m-%d").date() < today:
            return None
    except ValueError:
        return None

    # Title: prefer data-nu-etitle (clean), fall back to h2 text
    title = li.get("data-nu-etitle", "").strip()
    if not title:
        h2 = li.find("h2")
        title = " ".join(h2.stripped_strings) if h2 else ""

    # Event type label (live!, party, etc.) from span inside titleblock
    label_span = li.select_one(".nu-e-titleblock > span")
    event_type = label_span.get_text(strip=True) if label_span else ""

    # Ticket URL
    ticket_a = li.find("a", class_=lambda c: c and "nu-e-link-ticket" in c)
    ticket_url = ticket_a.get("href", "").split("?", 1)[0] if ticket_a else ""

    # Description from short-description block
    desc_div = li.find("div", class_=lambda c: c and "nu-e-shortdescription" in c)
    description = desc_div.get_text(" ", strip=True)[:2000] if desc_div else ""

    # Stable URL: use event ID from data-nu-eid if present, else construct slug
    eid = li.get("data-nu-eid", "").strip()
    if eid:
        url = f"{_LISTING}#{eid}"
    else:
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        url = f"{_LISTING}#{iso_date}-{slug}"

    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": "",
        "styles": event_type,
        "description": description,
        "start_date": iso_date,
        "end_date": iso_date,
        "doors_open": "",
        "start_time": start_time,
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


def _parse_edate(value: str) -> tuple:
    """Parse '2026-04-28 19:00:00' → ('2026-04-28', '19:00')."""
    m = re.match(r"(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})", value)
    if not m:
        return "", ""
    return m.group(1), m.group(2)
