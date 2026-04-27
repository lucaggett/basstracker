"""salzhaus.ch event scraper.

Salzhaus is a single venue in Winterthur. Event detail pages are linked from
the sitemap under ``/de/programm/<id>/<slug>``. The pages are server-rendered
HTML with no JSON-LD; we read ``og:title`` (which encodes title + date) and
scrape doors / price / ticket URL from the body.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, get_sitemap_event_urls, logger

SOURCE = "salzhaus"

_BASE = "https://www.salzhaus.ch"
_VENUE_NAME = "Salzhaus"
_VENUE_STREET = "Untere Vogelsangstrasse 6"
_VENUE_CITY = "Winterthur"
_VENUE_PLZ = "8400"
_VENUE_REGION = "ZH"

_CATEGORY_LABELS = {"spass", "live", "party", "konzert", "divers", "ü16", "u16"}


def get_event_urls() -> List[str]:
    """Return event detail URLs (``/de/programm/<id>/<slug>``) from the sitemap."""
    raw = get_sitemap_event_urls(f"{_BASE}/sitemap.xml", "/de/programm/")
    out: List[str] = []
    for url in raw:
        # Keep only detail pages: /de/programm/<numeric-id>/<slug>
        if re.search(r"/de/programm/\d+/", url):
            out.append(url)
    return out


def parse_event(url: str) -> Optional[Dict[str, str]]:
    logger.info("Parsing Salzhaus event: %s", url)
    html = fetch_url(url)
    if not html:
        logger.error("Failed to retrieve Salzhaus event page: %s", url)
        return None
    soup = BeautifulSoup(html, "html.parser")

    title, start_iso = _parse_og_title(soup)
    if not start_iso:
        logger.warning("Salzhaus: no parsable date for %s", url)
        return None

    body_text = soup.get_text(" ", strip=True)
    doors = _extract_time(body_text, ("Doors", "Türöffnung", "Einlass"))
    start = _extract_time(body_text, ("Beginn", "Showtime", "Konzert"))
    price, currency = _extract_price(body_text)
    ticket_url = _extract_ticket_url(soup)
    description = _extract_description(soup)
    styles = _extract_category(soup)
    region = resolve_canton(_VENUE_REGION, _VENUE_CITY)

    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": "",
        "styles": styles,
        "description": description,
        "start_date": start_iso,
        "end_date": start_iso,
        "doors_open": doors,
        "start_time": start,
        "venue_name": _VENUE_NAME,
        "street_address": _VENUE_STREET,
        "city": _VENUE_CITY,
        "region": region,
        "postal_code": _VENUE_PLZ,
        "ticket_price": price,
        "ticket_currency": currency,
        "ticket_url": ticket_url,
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _parse_og_title(soup: BeautifulSoup) -> tuple:
    """Salzhaus encodes "<Venue> | <Title> | DD.MM.YYYY" in og:title."""
    meta = soup.find("meta", property="og:title")
    if not meta:
        return "", ""
    raw = meta.get("content", "")
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) < 3:
        return raw, ""
    title = parts[1]
    date_part = parts[2]
    iso = ""
    m = re.match(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", date_part)
    if m:
        try:
            iso = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).strftime("%Y-%m-%d")
        except ValueError:
            iso = ""
    return title, iso


def _extract_time(text: str, labels: tuple) -> str:
    for label in labels:
        m = re.search(rf"{label}\s*([0-2]?\d)[:.]([0-5]\d)", text)
        if m:
            return f"{int(m.group(1)):02d}:{m.group(2)}"
    return ""


def _extract_price(text: str) -> tuple:
    """Salzhaus shows 'Vorverkauf NN CHF' / 'Abendkasse NN CHF'. Prefer Vorverkauf."""
    for label in ("Vorverkauf", "Abendkasse", "Eintritt"):
        m = re.search(rf"{label}\s*([0-9]+(?:[.,][0-9]+)?)\s*CHF", text)
        if m:
            return m.group(1).replace(",", "."), "CHF"
    m = re.search(r"([0-9]+(?:[.,][0-9]+)?)\s*CHF", text)
    if m:
        return m.group(1).replace(",", "."), "CHF"
    return "", ""


def _extract_ticket_url(soup: BeautifulSoup) -> str:
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "seetickets" in href or "ticketcorner" in href or "ticketino" in href:
            return href.split("?", 1)[0]  # strip tracking params
    return ""


def _extract_description(soup: BeautifulSoup) -> str:
    """The longest <p> on the page tends to be the lede — header/nav have short copy."""
    best = ""
    for p in soup.find_all("p"):
        text = p.get_text(" ", strip=True)
        if "newsletter" in text.lower() or "datenschutz" in text.lower():
            continue
        if len(text) > len(best):
            best = text
    return best[:2000]  # ScrapedEvent.description is Text but be polite


def _extract_category(soup: BeautifulSoup) -> str:
    """Surface Salzhaus' own event-type tag (Spass / Live / Party / ...) as a style hint."""
    for span in soup.find_all("span"):
        text = span.get_text(strip=True).lower()
        if text in _CATEGORY_LABELS:
            return span.get_text(strip=True)
    return ""
