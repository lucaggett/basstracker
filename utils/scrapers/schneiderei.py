"""schneiderei-club.ch event scraper (Zürich).

Schneiderei lists events at /events/ as div.event-item cards. Each card
contains the title, German-format date, performers, genres and venue
all inline — no detail-page fetch needed.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "schneiderei"

_BASE = "https://schneiderei-club.ch"
_LISTING = _BASE + "/events/"
_VENUE_NAME = "Die Schneiderei"
_VENUE_STREET = "Langstrasse 117"
_VENUE_CITY = "Zürich"
_VENUE_PLZ = "8004"
_VENUE_REGION = "ZH"

_DE_MONTHS = {
    "januar": 1, "februar": 2, "märz": 3, "april": 4,
    "mai": 5, "juni": 6, "juli": 7, "august": 8,
    "september": 9, "oktober": 10, "november": 11, "dezember": 12,
}

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    _event_cache.clear()
    html = fetch_url(_LISTING)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls: List[str] = []
    # Page uses Divi Builder: each event is a div.et_pb_row containing
    # ordered et_pb_text_inner blocks (date, title, performers) and an event link.
    # Older builds used div.event-item — try both.
    for div in soup.find_all("div", class_="event-item"):
        data = _extract_item_classic(div)
        if data:
            _event_cache[data["url"]] = data
            urls.append(data["url"])
    if not urls:
        for row in soup.find_all("div", class_=lambda c: c and "et_pb_row" in c):
            data = _extract_item_divi(row)
            if data:
                url = data["url"]
                if url not in _event_cache:
                    _event_cache[url] = data
                    urls.append(url)
    logger.info("Schneiderei: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    return _event_cache.get(url)


def _extract_item_classic(div) -> Optional[dict]:
    """Original div.event-item structure."""
    a = div.find("a", href=True)
    url = a["href"] if a else ""
    if not url:
        return None
    h3 = div.find("h3")
    title = h3.get_text(strip=True) if h3 else ""
    paras = div.find_all("p")
    date_str = paras[0].get_text(strip=True) if paras else ""
    performers = paras[1].get_text(strip=True) if len(paras) > 1 else ""
    genres = paras[2].get_text(strip=True) if len(paras) > 2 else ""
    return _build_record(url, title, date_str, performers, genres)


def _extract_item_divi(row) -> Optional[dict]:
    """Divi Builder row structure: ordered et_pb_text_inner blocks."""
    # Must have a link into /events/
    a = row.find("a", href=lambda h: h and "/events/" in h and h.count("/") > 4)
    if not a:
        return None
    url = a["href"]
    texts = [
        d.get_text(" ", strip=True)
        for d in row.find_all("div", class_=lambda c: c and "et_pb_text_inner" in c)
        if d.get_text(strip=True)
    ]
    if len(texts) < 2:
        return None
    # texts[0] = date, texts[1] = title, texts[2] = performers (optional)
    date_str = texts[0]
    title = texts[1]
    performers = texts[2] if len(texts) > 2 else ""
    return _build_record(url, title, date_str, performers, "")


def _build_record(url: str, title: str, date_str: str, performers: str, genres: str) -> Optional[dict]:
    if not url or not title:
        return None
    iso_date = _parse_de_date(date_str)
    if not iso_date:
        return None
    try:
        if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
            return None
    except ValueError:
        return None
    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": performers,
        "styles": genres,
        "description": "",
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
        "ticket_url": "",
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _parse_de_date(text: str) -> str:
    """Parse 'Donnerstag, 30. April 2026' → '2026-04-30'."""
    m = re.search(r"(\d{1,2})\.\s+(\w+)\s+(\d{4})", text, re.IGNORECASE)
    if not m:
        return ""
    day, month_name, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
    month = _DE_MONTHS.get(month_name)
    if not month:
        return ""
    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return ""
