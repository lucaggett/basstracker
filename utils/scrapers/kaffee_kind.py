"""kaffee-kind.ch event scraper (Luzern).

Kaffee Kind is a Lucerne bar with regular DJ nights. The home page lists
upcoming events as ``li.accordion__item`` blocks; each carries an English
date string (``Friday, 1. May 2026``) in ``h4.date``, the title in ``h3``,
the start time in ``h4.time``, and a short blurb. There are no per-event
URLs, so we synthesise a stable ``#anchor`` URL from the date + title.
The same template/CMS is used by klubkegelbahn.ch.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "kaffee_kind"

_BASE = "https://kaffee-kind.ch"
_VENUE_NAME = "Kaffee Kind"
_VENUE_STREET = "Erlenmattstrasse 6"
_VENUE_CITY = "Luzern"
_VENUE_PLZ = "6004"
_VENUE_REGION = "LU"

_EN_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
}

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    return _scrape(_BASE + "/", SOURCE, _VENUE_NAME, _VENUE_STREET,
                   _VENUE_CITY, _VENUE_PLZ, _VENUE_REGION, _event_cache)


def parse_event(url: str) -> Optional[Dict[str, str]]:
    return _event_cache.get(url)


def _scrape(base_url, source, venue_name, street, city, plz, region, cache) -> List[str]:
    cache.clear()
    html = fetch_url(base_url)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls: List[str] = []
    seen: set = set()
    for li in soup.find_all("li", class_=lambda c: c and "accordion__item" in c):
        data = _extract_item(li, base_url, source, venue_name, street, city, plz, region)
        if data and data["url"] not in seen:
            seen.add(data["url"])
            cache[data["url"]] = data
            urls.append(data["url"])
    logger.info("%s: found %d upcoming events", source, len(urls))
    return urls


def _extract_item(li, base_url, source, venue_name, street, city, plz, region) -> Optional[dict]:
    date_el = li.find("h4", class_="date")
    if not date_el:
        return None
    iso_date = _parse_date(date_el.get_text(" ", strip=True))
    if not iso_date:
        return None
    try:
        if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
            return None
    except ValueError:
        return None

    title_el = li.find("h3")
    title = title_el.get_text(" ", strip=True) if title_el else ""
    if not title:
        return None

    # The blurb h4 (no class) sits inside accordion-title alongside h3
    blurb = ""
    title_box = li.find("div", class_="accordion-title")
    if title_box:
        for h4 in title_box.find_all("h4"):
            cls = h4.get("class") or []
            if "date" in cls:
                continue
            blurb = h4.get_text(" ", strip=True)
            break

    panel = li.find("div", class_=lambda c: c and "accordion__panel" in c)
    start_time = ""
    description = blurb
    if panel:
        time_el = panel.find("h4", class_="time")
        if time_el:
            start_time = _parse_time(time_el.get_text(" ", strip=True))
        # Pull paragraphs from the panel as long-form description
        paras = [p.get_text(" ", strip=True) for p in panel.find_all("p")]
        paras = [p for p in paras if p]
        if paras:
            joined = " ".join(paras)
            description = (blurb + " — " + joined) if blurb else joined

    url = f"{base_url.rstrip('/')}/#{iso_date}-{_slugify(title)}"

    return {
        "source": source,
        "url": url,
        "title": title,
        "performers": "",
        "styles": "",
        "description": description[:2000],
        "start_date": iso_date,
        "end_date": iso_date,
        "doors_open": "",
        "start_time": start_time,
        "venue_name": venue_name,
        "street_address": street,
        "city": city,
        "region": resolve_canton(region, city),
        "postal_code": plz,
        "ticket_price": "",
        "ticket_currency": "",
        "ticket_url": "",
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _parse_date(text: str) -> str:
    """Parse 'Friday, 1. May 2026' → '2026-05-01'."""
    m = re.search(r"(\d{1,2})\.\s+([A-Za-zäöü]+)\s+(\d{4})", text)
    if not m:
        return ""
    day, month_name, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
    month = _EN_MONTHS.get(month_name)
    if not month:
        return ""
    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def _parse_time(text: str) -> str:
    m = re.search(r"(\d{1,2})[.:](\d{2})", text)
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else ""


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:60] or "event"
