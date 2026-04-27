"""ajz.ch event scraper (Aarau).

AJZ (Autonomes Jugendzentrum Aarau) lists events at /de-ch/chessu/programm/
as li[role="presentation"] tab elements. Each tab contains date, time, title,
genre and price inline. The collapsible tabpanel contains a "Share" link that
serves as the canonical per-event URL (its slug encodes the full date).
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "ajz"

_BASE = "https://ajz.ch"
_LISTING = _BASE + "/de-ch/chessu/programm/"
_VENUE_NAME = "AJZ Chessu"
_VENUE_STREET = "Zelglistrasse 10"
_VENUE_CITY = "Aarau"
_VENUE_PLZ = "5000"
_VENUE_REGION = "AG"

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    _event_cache.clear()
    html = fetch_url(_LISTING)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    today = date.today()
    urls: List[str] = []

    for li in soup.find_all("li", attrs={"role": "presentation"}):
        data = _extract_item(li, today)
        if data:
            url = data["url"]
            if url not in _event_cache:
                _event_cache[url] = data
                urls.append(url)

    logger.info("AJZ: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    return _event_cache.get(url)


def _extract_item(li, today: date) -> Optional[dict]:
    tab = li.find("div", attrs={"role": "tab"})
    if not tab:
        return None

    # Date ("30.04") and time range ("22:00–06:00") share the same class;
    # they are the first and second occurrences of div.font-extrabold.text-[15px]
    bold15 = tab.find_all(
        "div",
        class_=lambda c: c and "font-extrabold" in c and "text-[15px]" in c,
    )
    if not bold15:
        return None
    date_str = bold15[0].get_text(strip=True)      # "30.04"
    time_range = bold15[1].get_text(strip=True) if len(bold15) > 1 else ""  # "22:00–06:00"

    h2 = tab.find("h2")
    title = h2.get_text(strip=True) if h2 else ""
    h3 = tab.find("h3")
    subtitle = h3.get_text(strip=True) if h3 else ""

    # Genre: a font-extrabold div WITHOUT text-[15px]
    genre = ""
    for d in tab.find_all("div", class_=lambda c: c and "font-extrabold" in c):
        if "text-[15px]" not in " ".join(d.get("class", [])):
            genre = d.get_text(strip=True)
            break

    # Price: font-medium div matching "NN.-"
    price = ""
    for d in tab.find_all("div", class_=lambda c: c and "font-medium" in c):
        t = d.get_text(strip=True)
        m = re.search(r"(\d+)\.?-", t)
        if m:
            price = m.group(1)
            break

    # Canonical URL from the "Share" link in the tabpanel
    panel = li.find("div", attrs={"role": "tabpanel"})
    url = ""
    if panel:
        for a in panel.find_all("a", href=True):
            if "/programm/" in a["href"]:
                href = a["href"]
                url = href if href.startswith("http") else _BASE + href
                break

    # Derive ISO date: prefer the full date embedded in the URL slug,
    # fall back to parsing "DD.MM" with year inference.
    iso_date = _date_from_url(url) or _infer_date(date_str, today)
    if not iso_date:
        return None
    try:
        if datetime.strptime(iso_date, "%Y-%m-%d").date() < today:
            return None
    except ValueError:
        return None

    # Start time: first token before "–" in the time range
    start_time = ""
    if time_range:
        m = re.match(r"(\d{1,2}):(\d{2})", time_range)
        if m:
            start_time = f"{int(m.group(1)):02d}:{m.group(2)}"

    if not url:
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        url = f"{_LISTING}#{iso_date}-{slug}"

    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": subtitle,
        "styles": genre,
        "description": "",
        "start_date": iso_date,
        "end_date": iso_date,
        "doors_open": "",
        "start_time": start_time,
        "venue_name": _VENUE_NAME,
        "street_address": _VENUE_STREET,
        "city": _VENUE_CITY,
        "region": resolve_canton(_VENUE_REGION, _VENUE_CITY),
        "postal_code": _VENUE_PLZ,
        "ticket_price": price,
        "ticket_currency": "CHF" if price else "",
        "ticket_url": "",
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _date_from_url(url: str) -> str:
    """Extract YYYY-MM-DD from a URL slug like '…-2026-05-01/'."""
    m = re.search(r"-(\d{4})-(\d{2})-(\d{2})/?$", url)
    if m:
        try:
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3))).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return ""


def _infer_date(date_str: str, today: date) -> str:
    """Parse 'DD.MM' with year inferred from today."""
    m = re.match(r"(\d{1,2})\.(\d{1,2})", date_str.strip())
    if not m:
        return ""
    day, month = int(m.group(1)), int(m.group(2))
    year = today.year
    try:
        d = date(year, month, day)
    except ValueError:
        return ""
    if d < today:
        year += 1
        try:
            d = date(year, month, day)
        except ValueError:
            return ""
    return d.strftime("%Y-%m-%d")
