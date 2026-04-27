"""club.badbonn.ch event scraper (Düdingen, FR).

Bad Bonn lists events at /program as div.program-row elements, with year,
month, day and time in separate columns. We collect detail-page URLs from
the row links and parse each detail page for title, description and price.
The detail page article element exposes data-date, data-time and data-price
attributes, avoiding fragile text parsing.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "badbonn"

_BASE = "https://club.badbonn.ch"
_LISTING = _BASE + "/program"
_VENUE_NAME = "Bad Bonn"
_VENUE_STREET = "Hauptstrasse 52"
_VENUE_CITY = "Düdingen"
_VENUE_PLZ = "3186"
_VENUE_REGION = "FR"


def get_event_urls() -> List[str]:
    html = fetch_url(_LISTING)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls: List[str] = []
    seen: set = set()
    for row in soup.find_all("div", class_="program-row"):
        a = row.find("a", href=True)
        if not a:
            continue
        href = a["href"]
        url = href if href.startswith("http") else _BASE + href
        if url not in seen:
            seen.add(url)
            urls.append(url)
    logger.info("Bad Bonn: found %d event URLs", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    logger.info("Parsing Bad Bonn event: %s", url)
    html = fetch_url(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")

    article = soup.find("article", class_="show")
    if not article:
        return None

    # data-title is cleaner than the h1 which uses decorative Unicode typography
    title = (article.get("data-title") or "").strip()
    if not title:
        h1 = article.find("h1")
        title = h1.get_text(strip=True) if h1 else ""

    date_str = (article.get("data-date") or "").strip()  # "01.05.2026"
    iso_date = _parse_dd_mm_yyyy(date_str)
    if not iso_date:
        return None
    try:
        if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
            return None
    except ValueError:
        return None

    start_time = (article.get("data-time") or "").strip()
    price_raw = (article.get("data-price") or "").strip()
    price = price_raw if price_raw and price_raw not in ("0", "0.0") else ""

    text_div = article.find("div", class_="show-text")
    description = text_div.get_text(" ", strip=True)[:2000] if text_div else ""

    ticket_url = _find_ticket_url(soup)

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
        "ticket_price": price,
        "ticket_currency": "CHF" if price else "",
        "ticket_url": ticket_url,
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _parse_dd_mm_yyyy(text: str) -> str:
    """Parse '01.05.2026' → '2026-05-01'."""
    m = re.match(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text.strip())
    if not m:
        return ""
    try:
        return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def _find_ticket_url(soup: BeautifulSoup) -> str:
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if any(k in href.lower() for k in ("seetickets", "starticket", "ticketcorner", "petzi", "dice.fm")):
            return href
    return ""
