"""schuur.ch event scraper.

Konzerthaus Schuur is a Lucerne venue running TYPO3. No JSON-LD; we read the
homepage to harvest event-detail URLs (``/programm/events/event-details/<slug>``)
and parse fields from the structured info-block in the page body
(``Datum``, ``Preis``, ``Wo``, ``Türöffnung``, ``Beginn``, ``Ende``).

The slug ends with ``DD-MM-YYYY-konzerthaus-schuur-luzern`` which we use as a
date fallback when body parsing fails.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "schuur"

_BASE = "https://www.schuur.ch"
_VENUE_NAME = "Konzerthaus Schüür"
_VENUE_STREET = "Tribschenstrasse 47"
_VENUE_CITY = "Luzern"
_VENUE_PLZ = "6005"
_VENUE_REGION = "LU"

_GERMAN_MONTHS = {
    "jan": 1, "feb": 2, "mär": 3, "maer": 3, "apr": 4, "mai": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "okt": 10, "nov": 11, "dez": 12,
    "januar": 1, "februar": 2, "märz": 3, "april": 4, "juni": 6, "juli": 7,
    "august": 8, "september": 9, "oktober": 10, "november": 11, "dezember": 12,
}


def get_event_urls() -> List[str]:
    home = fetch_url(f"{_BASE}/programm")
    if not home:
        return []
    # The site uses absolute hrefs; accept either form.
    raw = sorted(set(re.findall(
        r'href="((?:https?://www\.schuur\.ch)?/programm/events/event-details/[^"]+)"',
        home,
    )))
    return [u if u.startswith("http") else _BASE + u for u in raw]


def parse_event(url: str) -> Optional[Dict[str, str]]:
    logger.info("Parsing Schuur event: %s", url)
    html = fetch_url(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)

    title = _meta(soup, "og:title")
    description = _meta(soup, "og:description")

    iso_date = _parse_date(text) or _date_from_slug(url)
    if not iso_date:
        logger.warning("Schuur: no parsable date for %s", url)
        return None

    doors = _grab(text, r"Türöffnung\s+(\d{1,2}:\d{2})")
    start = _grab(text, r"Beginn\s+(\d{1,2}:\d{2})")
    price = _grab(text, r"Preis\s+CHF\s+([0-9.,]+)")
    ticket_url = _find_ticket_url(soup)
    region = resolve_canton(_VENUE_REGION, _VENUE_CITY)

    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": "",
        "styles": "",
        "description": (description or "")[:2000],
        "start_date": iso_date,
        "end_date": iso_date,
        "doors_open": doors,
        "start_time": start,
        "venue_name": _VENUE_NAME,
        "street_address": _VENUE_STREET,
        "city": _VENUE_CITY,
        "region": region,
        "postal_code": _VENUE_PLZ,
        "ticket_price": price.replace(",", ".") if price else "",
        "ticket_currency": "CHF" if price else "",
        "ticket_url": ticket_url,
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _meta(soup: BeautifulSoup, prop: str) -> str:
    m = soup.find("meta", property=prop)
    return (m.get("content") or "").strip() if m else ""


def _grab(text: str, pattern: str) -> str:
    m = re.search(pattern, text, re.I)
    return m.group(1) if m else ""


def _parse_date(text: str) -> str:
    """Body shows e.g. 'Datum Di. 11. Aug. 2026'."""
    m = re.search(
        r"Datum\s+\w+\.?\s+(\d{1,2})\.\s*([A-Za-zäöüÄÖÜ]+)\.?\s+(\d{4})",
        text,
    )
    if not m:
        return ""
    day, month_raw, year = m.group(1), m.group(2), m.group(3)
    month = _GERMAN_MONTHS.get(month_raw.lower().rstrip("."), 0)
    if not month:
        return ""
    try:
        return datetime(int(year), month, int(day)).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def _date_from_slug(url: str) -> str:
    """Slug ends ``-DD-MM-YYYY-konzerthaus-schuur-luzern``."""
    m = re.search(r"-(\d{2})-(\d{2})-(\d{4})-konzerthaus", url)
    if not m:
        return ""
    try:
        return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def _find_ticket_url(soup: BeautifulSoup) -> str:
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if any(k in href.lower() for k in ("seetickets", "ticketcorner", "ticketino", "starticket")):
            return href.split("?", 1)[0]
    return ""
