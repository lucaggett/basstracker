"""kaserne-basel.ch event scraper (Basel).

Kaserne Basel renders its homepage via Svelte. Each event is a div.spotlight
containing an <add-to-calendar-button> web-component element whose attributes
(name, startdate, starttime, location) expose machine-readable metadata without
any JS execution — html.parser sees them as plain HTML attributes.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "kaserne_basel"

_BASE = "https://www.kaserne-basel.ch"
_VENUE_NAME = "Kaserne Basel"
_VENUE_STREET = "Klybeckstrasse 1b"
_VENUE_CITY = "Basel"
_VENUE_PLZ = "4057"
_VENUE_REGION = "BS"

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    _event_cache.clear()
    html = fetch_url(_BASE + "/")
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls: List[str] = []
    seen: set = set()
    for div in soup.find_all("div", class_=lambda c: c and "spotlight" in c):
        data = _extract_spotlight(div)
        if data and data["url"] not in seen:
            seen.add(data["url"])
            _event_cache[data["url"]] = data
            urls.append(data["url"])
    logger.info("Kaserne Basel: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    return _event_cache.get(url)


def _extract_spotlight(div) -> Optional[dict]:
    cal_btn = div.find("add-to-calendar-button")
    if not cal_btn:
        return None

    name = (cal_btn.get("name") or "").strip()
    start_date = (cal_btn.get("startdate") or "").strip()  # YYYY-MM-DD
    start_time = (cal_btn.get("starttime") or "").strip()  # HH:MM

    if not name or not start_date:
        return None
    try:
        if datetime.strptime(start_date, "%Y-%m-%d").date() < date.today():
            return None
    except ValueError:
        return None

    # Doors time: first <time> element inside the .times span
    doors = ""
    times_span = div.find("span", class_=lambda c: c and "times" in c)
    if times_span:
        first_time = times_span.find("time")
        if first_time:
            doors = first_time.get_text(strip=True)

    # Short description
    headline_p = div.find("p", class_=lambda c: c and "headline" in c)
    description = headline_p.get_text(strip=True) if headline_p else ""

    # Canonical detail URL — site switches between /de/ and /en/ prefixes
    detail_url = ""
    for a in div.find_all("a", href=True):
        href = a.get("href", "")
        if re.search(r"/(de|en)/events/", href):
            detail_url = _BASE + href if href.startswith("/") else href
            break

    # External ticket link
    ticket_url = ""
    ticket_a = div.find("a", class_=lambda c: c and "external-ticket" in c)
    if ticket_a:
        ticket_url = ticket_a.get("href", "")

    if not detail_url:
        return None

    return {
        "source": SOURCE,
        "url": detail_url,
        "title": name,
        "performers": "",
        "styles": "",
        "description": description,
        "start_date": start_date,
        "end_date": start_date,
        "doors_open": doors,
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
