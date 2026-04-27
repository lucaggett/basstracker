"""gaskessel.ch event scraper (Bern).

Events are listed at /programm/ as accordion cards (article.eventpreview).
All data (date, title, genre, doors time, price, ticket URL) is embedded inline
in the listing — no detail-page fetch needed. Data is cached during
get_event_urls() and served from cache in parse_event().
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "gaskessel"

_BASE = "https://gaskessel.ch"
_LISTING = _BASE + "/programm/"
_VENUE_NAME = "Gaskessel"
_VENUE_STREET = "Sandrainstrasse 25"
_VENUE_CITY = "Bern"
_VENUE_PLZ = "3007"
_VENUE_REGION = "BE"

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    _event_cache.clear()
    html = fetch_url(_LISTING)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls: List[str] = []
    for article in soup.find_all("article", class_="eventpreview"):
        data = _extract_article(article)
        if data:
            url = data["url"]
            _event_cache[url] = data
            urls.append(url)
    logger.info("Gaskessel: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    return _event_cache.get(url)


def _extract_article(article) -> Optional[dict]:
    link = article.find("a", class_="previewlink")
    if not link:
        return None
    data_url = link.get("data-url", "")
    if not data_url:
        return None
    url = _BASE + data_url if data_url.startswith("/") else data_url

    date_el = link.find("span", class_="eventdatum")
    iso_date = _parse_date(date_el.get_text(strip=True) if date_el else "")
    if not iso_date:
        return None
    try:
        if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
            return None
    except ValueError:
        return None

    title_el = link.find("h2", class_="eventname")
    title = title_el.get_text(strip=True) if title_el else ""

    genre_el = link.find("div", class_="eventgenre")
    genre = genre_el.get_text(" ", strip=True) if genre_el else ""

    doors = price = ticket_url = ""
    infobox = article.find("div", class_="infobox")
    if infobox:
        for row in infobox.find_all("div", class_="trow"):
            cells = row.find_all("div", class_="tcell")
            if len(cells) == 2:
                label = cells[0].get_text(strip=True).lower()
                value = cells[1].get_text(strip=True)
                if label == "doors":
                    doors = _parse_time(value)
                elif label in ("vorverkauf", "eintritt"):
                    price = _parse_price(value)
        ticket_a = infobox.find("a", class_="ticketlink")
        if ticket_a:
            ticket_url = ticket_a.get("href", "")

    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": "",
        "styles": genre,
        "description": "",
        "start_date": iso_date,
        "end_date": iso_date,
        "doors_open": doors,
        "start_time": "",
        "venue_name": _VENUE_NAME,
        "street_address": _VENUE_STREET,
        "city": _VENUE_CITY,
        "region": resolve_canton(_VENUE_REGION, _VENUE_CITY),
        "postal_code": _VENUE_PLZ,
        "ticket_price": price,
        "ticket_currency": "CHF" if price else "",
        "ticket_url": ticket_url,
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _parse_date(text: str) -> str:
    """Parse 'Fr 01.05.26' or 'Fr 01.05.2026' → '2026-05-01'."""
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{2,4})", text)
    if not m:
        return ""
    day, month, yr = int(m.group(1)), int(m.group(2)), int(m.group(3))
    year = 2000 + yr if yr < 100 else yr
    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def _parse_time(value: str) -> str:
    m = re.search(r"(\d{1,2}):(\d{2})", value)
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else ""


def _parse_price(value: str) -> str:
    m = re.search(r"([0-9]+(?:[.,][0-9]+)?)", value)
    if m:
        v = m.group(1).replace(",", ".")
        return v if float(v) > 0 else ""
    return ""
