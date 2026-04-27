"""neubad.org event scraper (Luzern).

Neubad is a Lucerne cultural space. Events are grouped by date under
div.item-list.cal containers, each holding an h3 date heading and a nested
ul of li.zeile event rows. All data needed is on the listing page; no
detail-page fetch. Year is inferred from the current date.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "neubad"

_BASE = "https://neubad.org"
_LISTING = _BASE + "/veranstaltungen"
_VENUE_NAME = "Neubad"
_VENUE_STREET = "Bireggstrasse 36"
_VENUE_CITY = "Luzern"
_VENUE_PLZ = "6003"
_VENUE_REGION = "LU"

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
    today = date.today()
    urls: List[str] = []

    # Outer day-group containers have both 'item-list' and 'cal' but NOT 'w3-ul'
    for group in soup.find_all(
        "div",
        class_=lambda c: c and "item-list" in c and "cal" in c and "w3-ul" not in c,
    ):
        h3 = group.find("h3")
        if not h3:
            continue
        iso_date = _parse_date_heading(h3.get_text(strip=True), today)
        if not iso_date:
            continue

        for li in group.find_all("li", class_="zeile"):
            data = _extract_li(li, iso_date)
            if data:
                url = data["url"]
                if url not in _event_cache:
                    _event_cache[url] = data
                    urls.append(url)

    logger.info("Neubad: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    return _event_cache.get(url)


def _extract_li(li, iso_date: str) -> Optional[dict]:
    vorschau = li.find("div", class_="vorschau")
    if not vorschau:
        return None

    a = vorschau.find("a", href=True)
    if not a:
        return None
    href = a["href"]
    url = href if href.startswith("http") else _BASE + href

    title_span = vorschau.find("span", class_="title")
    title = title_span.get_text(strip=True) if title_span else ""
    if not title:
        return None

    # Time is in the sibling .views-field-field-datum-event-3 div, not in vorschau
    time_div = li.find("div", class_=lambda c: c and "views-field-field-datum-event-3" in c)
    start_time = ""
    if time_div:
        t = time_div.get_text(strip=True)
        m = re.match(r"(\d{1,2}):(\d{2})", t)
        if m:
            start_time = f"{int(m.group(1)):02d}:{m.group(2)}"

    kat = vorschau.find("span", class_="kategorie")
    category = kat.get_text(strip=True) if kat else ""

    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": "",
        "styles": category,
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
        "ticket_price": "",
        "ticket_currency": "",
        "ticket_url": "",
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _parse_date_heading(text: str, today: date) -> str:
    """Parse 'Mi. 29. April' or 'Sonntag, 10. Mai – ...' → ISO date.

    Range headings (exhibitions) use the start date.
    Returns '' if the date is in the past.
    """
    # Normalise: strip trailing whitespace, take only the first date for ranges
    if "–" in text:
        text = text.split("–")[0]

    m = re.search(r"(\d{1,2})\.\s+(\w+)", text, re.I)
    if not m:
        return ""
    day = int(m.group(1))
    month_name = m.group(2).lower()
    month = _DE_MONTHS.get(month_name)
    if not month:
        return ""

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
