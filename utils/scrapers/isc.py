"""isc-club.ch event scraper.

ISC is a Bern club running WordPress with a custom theme. Events are exposed
via the WP sitemap (``wp-sitemap-posts-events-1.xml``). Detail pages embed an
"add to calendar" widget whose hidden ``atc_date_start`` / ``atc_date_end``
spans give us machine-readable timestamps; the rest (price, lineup) is in
plain body text.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, get_sitemap_event_urls, logger

SOURCE = "isc"

_BASE = "https://isc-club.ch"
_VENUE_NAME = "ISC Club"
_VENUE_STREET = "Neubrückstrasse 10"
_VENUE_CITY = "Bern"
_VENUE_PLZ = "3012"
_VENUE_REGION = "BE"


def get_event_urls() -> List[str]:
    """WP sitemaps list posts oldest-first; reverse so the orchestrator hits
    upcoming events before wading through the past. ``parse_event`` skips
    anything dated before today, so once we hit the cutoff we still iterate
    the rest, but only the recent slice produces DB writes."""
    urls = get_sitemap_event_urls(
        f"{_BASE}/wp-sitemap-posts-events-1.xml", "/programm/",
    )
    return list(reversed(urls))


def parse_event(url: str) -> Optional[Dict[str, str]]:
    logger.info("Parsing ISC event: %s", url)
    html = fetch_url(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")

    iso_date, start_time = _parse_atc_date(soup)
    if not iso_date:
        return None
    try:
        if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
            return None
    except ValueError:
        pass

    title = _strip_venue_prefix(_meta(soup, "og:title"))
    description = _meta(soup, "og:description")
    text = soup.get_text(" ", strip=True)

    doors = _grab(text, r"(?:T[uü]r[oö]ffnung|Doors)\s+(\d{1,2}:\d{2})")
    end_time = _grab(text, r"Ende\s+(\d{1,2}:\d{2})")
    price = _grab(text, r"Eintritt\s+CHF\s+([0-9.,]+)")
    styles = _grab(text, r"Genre[:\s]+([^\.|\n]{1,80}?)(?:\s+Beginn|\s+Eintritt)")
    ticket_url = _find_ticket_url(soup)

    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": "",
        "styles": styles.strip(),
        "description": description[:2000],
        "start_date": iso_date,
        "end_date": iso_date,
        "doors_open": doors,
        "start_time": start_time,
        "venue_name": _VENUE_NAME,
        "street_address": _VENUE_STREET,
        "city": _VENUE_CITY,
        "region": resolve_canton(_VENUE_REGION, _VENUE_CITY),
        "postal_code": _VENUE_PLZ,
        "ticket_price": price.replace(",", ".") if price else "",
        "ticket_currency": "CHF" if price else "",
        "ticket_url": ticket_url,
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _parse_atc_date(soup: BeautifulSoup) -> tuple:
    """Add-to-calendar widget exposes ISO timestamps in hidden spans."""
    span = soup.find(class_="atc_date_start")
    if not span:
        return "", ""
    raw = span.get_text(strip=True)
    m = re.match(r"(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})", raw)
    if not m:
        return "", ""
    return m.group(1), m.group(2)


def _meta(soup: BeautifulSoup, prop: str) -> str:
    m = soup.find("meta", property=prop)
    return (m.get("content") or "").strip() if m else ""


def _strip_venue_prefix(name: str) -> str:
    """og:title format: 'ISC Club Bern | <Title>' → '<Title>'."""
    return re.sub(r"^ISC Club Bern\s*\|\s*", "", name, flags=re.I).strip()


def _grab(text: str, pattern: str) -> str:
    m = re.search(pattern, text, re.I)
    return m.group(1) if m else ""


def _find_ticket_url(soup: BeautifulSoup) -> str:
    for a in soup.find_all("a", href=True):
        href = a["href"]
        low = href.lower()
        if any(k in low for k in (
            "ticketcorner", "starticket", "ticketino",
            "rausgegangen", "ticketbar", "seetickets", "petzi",
        )):
            return href.split("?", 1)[0]
    return ""
