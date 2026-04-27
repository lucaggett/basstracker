"""cave12.org event scraper (Genève).

Cave 12 is a Geneva experimental-electronic venue. Events are listed on the
homepage as article.art-box elements. Each contains an anchor with class
value-title whose title attribute holds an ISO datetime ('2026-04-27T21:00'),
making date parsing trivial without visiting individual event pages.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "cave12"

_BASE = "https://www.cave12.org"
_VENUE_NAME = "Cave 12"
_VENUE_STREET = "52 Rue des Bains"
_VENUE_CITY = "Genève"
_VENUE_PLZ = "1205"
_VENUE_REGION = "GE"

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    _event_cache.clear()
    html = fetch_url(_BASE + "/")
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls: List[str] = []
    seen: set = set()
    for article in soup.find_all("article", class_=lambda c: c and "art-box" in c):
        data = _extract_article(article)
        if data and data["url"] not in seen:
            seen.add(data["url"])
            _event_cache[data["url"]] = data
            urls.append(data["url"])
    logger.info("Cave12: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    return _event_cache.get(url)


def _extract_article(article) -> Optional[dict]:
    # The a.value-title anchor carries the ISO datetime in its title attribute
    value_a = article.find("a", class_=lambda c: c and "value-title" in c)
    if not value_a:
        return None

    href = value_a.get("href", "")
    url = href if href.startswith("http") else _BASE + href
    if not url:
        return None

    dt_str = value_a.get("title", "")  # "2026-04-27T21:00"
    iso_date, start_time = _split_iso(dt_str)
    if not iso_date:
        return None
    try:
        if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
            return None
    except ValueError:
        return None

    # Title from span.summary (microformat field)
    summary = article.find("span", class_="summary")
    title = summary.get_text(strip=True) if summary else ""
    if not title:
        title = url.rstrip("/").rsplit("/", 1)[-1].replace("-", " ").title()

    # Short description from div.introduction
    intro = article.find("div", class_=lambda c: c and "introduction" in c)
    description = ""
    if intro:
        desc_a = intro.find("a", class_=lambda c: c and "description" in c)
        if desc_a:
            description = desc_a.get_text(" ", strip=True)[:2000]
        else:
            description = intro.get_text(" ", strip=True)[:2000]

    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": "",
        "styles": "",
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
        "ticket_url": "",
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _split_iso(value: str) -> tuple:
    """Return (date_str, time_str) from 'YYYY-MM-DDTHH:MM' or ''."""
    if not value:
        return "", ""
    m = re.match(r"(\d{4}-\d{2}-\d{2})(?:T(\d{2}:\d{2}))?", value)
    if not m:
        return "", ""
    return m.group(1), m.group(2) or ""
