"""hiveclub.ch event scraper (Zürich).

The Hive is a Zürich electronic-music club at Geroldstrasse 5. The /programm
page SSRs every upcoming event into ``div.event-wrapper1`` blocks (one per
event) containing the title, an ``a`` linking to ``/events/<slug>/``, the date
formatted ``DD. <Month> YYYY um HH:MM`` (months mixed German + English), and a
free-text body that holds the lineup. We extract everything from the listing,
so detail pages aren't fetched.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "hiveclub"

_BASE = "https://www.hiveclub.ch"
_LISTING = _BASE + "/programm/"
_VENUE_NAME = "Hive Club"
_VENUE_STREET = "Geroldstrasse 5"
_VENUE_CITY = "Zürich"
_VENUE_PLZ = "8005"
_VENUE_REGION = "ZH"

_MONTHS = {
    "januar": 1, "january": 1, "jan": 1,
    "februar": 2, "february": 2, "feb": 2,
    "märz": 3, "maerz": 3, "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "mai": 5, "may": 5,
    "juni": 6, "june": 6, "jun": 6,
    "juli": 7, "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sept": 9, "sep": 9,
    "oktober": 10, "october": 10, "oct": 10, "okt": 10,
    "november": 11, "nov": 11,
    "dezember": 12, "december": 12, "dec": 12, "dez": 12,
}

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    _event_cache.clear()
    html = fetch_url(_LISTING)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")

    urls: List[str] = []
    seen: set = set()
    today = date.today()
    for wrap in soup.select("div.event-wrapper1"):
        a = wrap.find("a", href=re.compile(r"/events/"))
        if not a:
            continue
        href = a["href"]
        if href.endswith("/events/") or href == "/events/":
            continue
        url = href if href.startswith("http") else _BASE + href

        text = wrap.get_text(" ", strip=True)
        iso, start_time = _parse_date(text)
        if not iso:
            continue
        try:
            if datetime.strptime(iso, "%Y-%m-%d").date() < today:
                continue
        except ValueError:
            continue

        title = a.get_text(" ", strip=True)
        if not title:
            h = wrap.find(["h1", "h2", "h3", "h4"])
            title = h.get_text(strip=True) if h else ""

        body = re.sub(
            r"^\s*" + re.escape(title) + r"\s*", "", text, count=1
        )
        body = re.sub(
            r"^\d{1,2}\.\s*[A-Za-zäöüÄÖÜ]+\s+20\d{2}\s+um\s+\d{1,2}:\d{2}\s*",
            "", body, count=1,
        ).strip()

        if url in seen:
            continue
        seen.add(url)
        urls.append(url)
        _event_cache[url] = {
            "title": title,
            "iso": iso,
            "start_time": start_time,
            "body": body,
        }
    logger.info("Hive Club: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    ev = _event_cache.get(url)
    if not ev:
        return None

    body = ev["body"]
    description = body[:2000]
    performers = _extract_lineup(body)

    return {
        "source": SOURCE,
        "url": url,
        "title": ev["title"],
        "performers": performers,
        "styles": "",
        "description": description,
        "start_date": ev["iso"],
        "end_date": ev["iso"],
        "doors_open": "",
        "start_time": ev["start_time"],
        "venue_name": _VENUE_NAME,
        "street_address": _VENUE_STREET,
        "city": _VENUE_CITY,
        "region": resolve_canton(_VENUE_REGION, _VENUE_CITY),
        "postal_code": _VENUE_PLZ,
        "ticket_price": "",
        "ticket_currency": "",
        "ticket_url": "",
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _parse_date(text: str) -> tuple:
    m = re.search(
        r"\b(\d{1,2})\.\s*([A-Za-zäöüÄÖÜ]+)\s+(20\d{2})\s+um\s+(\d{1,2}):(\d{2})",
        text,
    )
    if not m:
        return "", ""
    day = int(m.group(1))
    month = _MONTHS.get(m.group(2).lower())
    if not month:
        return "", ""
    year = int(m.group(3))
    hour, minute = int(m.group(4)), int(m.group(5))
    try:
        iso = datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return "", ""
    return iso, f"{hour:02d}:{minute:02d}"


def _extract_lineup(body: str) -> str:
    """When the body is a flat list of DJ names (optionally split by room labels
    like ``DISCO:`` or ``TANZSTUBE:``) we surface it as performers; otherwise
    leave performers empty so descriptive prose doesn't masquerade as a lineup.
    """
    if not body:
        return ""
    body = re.sub(r"\bFacebook\b.*$", "", body, flags=re.I).strip()
    # Sentence/prose looks like "…" ellipses or "<word>. <lowercase>" boundaries;
    # both rule out a clean lineup. Bare-initial DJ names (e.g. "S.O.V.") are
    # always followed by an uppercase letter or whitespace, so they're fine.
    if "…" in body or re.search(r"\.\s+[a-zäöü]", body):
        return ""
    cleaned = re.sub(
        r"\b(?:DISCO|TANZSTUBE|SPECIAL|GARTEN|FRIGO|MAINFLOOR|WOHNZIMMER|SALON):\s*",
        ", ", body, flags=re.I,
    )
    cleaned = re.sub(r"[\s,]+", " ", cleaned).strip(" ,")
    return cleaned[:300]
