"""jurrecords.ch event scraper (Aarau).

JUR Records is an Aarau Drum & Bass record store / collective that hosts
sessions at varying venues. The Gatsby-built /events page SSRs each upcoming
event as ``<a class="styles-module--event--…">Title MMM DD, YYYY</a>``,
followed by an h2 ``Past Events`` divider. Detail pages carry a ``Wo? <Venue>,
<City>`` line we use to override the default Aarau location when present.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "jurrecords"

_BASE = "https://www.jurrecords.ch"
_LISTING = _BASE + "/events"
_DEFAULT_VENUE_NAME = "JUR Records"
_DEFAULT_STREET = "Ochsengässli 7"
_DEFAULT_CITY = "Aarau"
_DEFAULT_PLZ = "5000"
_DEFAULT_REGION = "AG"

_EN_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
}

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    _event_cache.clear()
    html = fetch_url(_LISTING)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")

    # The 'Past Events' h2 marks the boundary; everything before it is upcoming.
    past_marker = None
    for h in soup.find_all(["h1", "h2"]):
        if "past events" in h.get_text(strip=True).lower():
            past_marker = h
            break

    urls: List[str] = []
    seen: set = set()
    for a in soup.find_all("a", class_=lambda c: c and any("--event--" in cls for cls in (c if isinstance(c, list) else [c]))):
        if past_marker and _comes_after(a, past_marker):
            continue
        href = a.get("href", "")
        if not href:
            continue
        url = _BASE + href if href.startswith("/") else href

        text = a.get_text(" ", strip=True)
        iso_date = _parse_text_date(text)
        if not iso_date:
            continue
        try:
            if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
                continue
        except ValueError:
            continue

        title = re.sub(r"\s*[A-Za-z]+\s+\d{1,2},\s*\d{4}\s*$", "", text).strip()
        cancelled = title.lower().startswith("abgesagt")

        # Cache the listing-derived data; parse_event will enrich.
        _event_cache[url] = {
            "title": title,
            "iso_date": iso_date,
            "cancelled": cancelled,
        }
        if url not in seen:
            seen.add(url)
            urls.append(url)
    logger.info("JUR Records: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    base = _event_cache.get(url, {})
    iso_date = base.get("iso_date") or ""
    if not iso_date:
        return None

    logger.info("Parsing JUR Records event: %s", url)
    html = fetch_url(url)
    description = ""
    venue_name = _DEFAULT_VENUE_NAME
    street = _DEFAULT_STREET
    city = _DEFAULT_CITY
    plz = _DEFAULT_PLZ
    region = _DEFAULT_REGION

    if html:
        soup = BeautifulSoup(html, "html.parser")
        body_text = soup.get_text(" ", strip=True)
        # Description = body up to the address footer
        body_text = re.sub(r"JUR Records\s+Ochsengässli\s*7\s+5000\s+Aarau\s*$", "", body_text).strip()
        # Trim navigation prefix
        body_text = re.sub(r"^.*?Alle Events\s+", "", body_text)
        body_text = re.sub(r"^" + re.escape(base.get("title", "")) + r"\s+", "", body_text)
        description = body_text[:2000]

        m = re.search(r"Wo\?\s*([^,]+?),\s*([A-Za-zäöüÄÖÜéè\-]+)", body_text)
        if m:
            venue_name = m.group(1).strip()
            city = m.group(2).strip()
            street = ""
            plz = ""
            region = resolve_canton("", city)

    return {
        "source": SOURCE,
        "url": url,
        "title": base.get("title", ""),
        "performers": "",
        "styles": "Drum & Bass",
        "description": description,
        "start_date": iso_date,
        "end_date": iso_date,
        "doors_open": "",
        "start_time": "",
        "venue_name": venue_name,
        "street_address": street,
        "city": city,
        "region": resolve_canton(region, city) if region else resolve_canton("", city),
        "postal_code": plz,
        "ticket_price": "",
        "ticket_currency": "",
        "ticket_url": "",
        "organizer": "JUR Records",
        "event_status": "EventCancelled" if base.get("cancelled") else "EventScheduled",
    }


def _parse_text_date(text: str) -> str:
    """Parse 'Title May 01, 2026' tail → '2026-05-01'."""
    m = re.search(r"([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})\s*$", text)
    if not m:
        return ""
    month = _EN_MONTHS.get(m.group(1).lower())
    if not month:
        return ""
    day, year = int(m.group(2)), int(m.group(3))
    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def _comes_after(node, marker) -> bool:
    """True if *node* appears after *marker* in document order."""
    for el in marker.find_all_next():
        if el is node:
            return True
    return False
