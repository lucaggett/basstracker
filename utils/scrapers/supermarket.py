"""supermarket.li event scraper (Zürich).

Despite the .li TLD, Supermarket Club is a Zürich techno/electronic venue at
Geroldstrasse 17 (operated by Parabol GmbH, Zug). The site is WordPress with
the ``tc_events`` custom post type — events live at ``/events/<slug>/`` and are
listed both on ``/events/`` and a dedicated ``wp-sitemap-posts-tc_events-1.xml``.
The detail page exposes the title twice (``<title>`` and an ``h2`` heading)
and a date range ``D. Month YYYY HH:MM – D. Month YYYY HH:MM`` rendered into a
plain ``elementor-widget-text-editor`` block.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "supermarket"

_BASE = "https://supermarket.li"
_LISTING = _BASE + "/events/"
_VENUE_NAME = "Supermarket Club"
_VENUE_STREET = "Geroldstrasse 17"
_VENUE_CITY = "Zürich"
_VENUE_PLZ = "8005"
_VENUE_REGION = "ZH"

_EN_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2,
    "march": 3, "mar": 3, "april": 4, "apr": 4,
    "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}

_DE_MONTHS = {
    "januar": 1, "februar": 2, "märz": 3, "maerz": 3, "april": 4,
    "mai": 5, "juni": 6, "juli": 7, "august": 8,
    "september": 9, "oktober": 10, "november": 11, "dezember": 12,
}


def get_event_urls() -> List[str]:
    html = fetch_url(_LISTING)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls: List[str] = []
    seen: set = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        m = re.search(r"^https?://(?:www\.)?supermarket\.li/events/([^/]+)/$", href)
        if not m or m.group(1) == "":
            continue
        if href not in seen:
            seen.add(href)
            urls.append(href)
    logger.info("Supermarket: found %d event links", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    logger.info("Parsing Supermarket event: %s", url)
    html = fetch_url(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")

    title = _extract_title(soup)
    if not title:
        return None

    iso_date, start_time = _extract_date_time(soup)
    if not iso_date:
        logger.warning("Supermarket: no date for %s", url)
        return None
    try:
        if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
            return None
    except ValueError:
        return None

    performers = _extract_lineup(soup, title)
    description = _extract_description(soup, title, performers)

    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": performers,
        "styles": "",
        "description": description[:2000],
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
        "organizer": "Supermarket Club",
        "event_status": "EventScheduled",
    }


def _extract_title(soup: BeautifulSoup) -> str:
    # Prefer the first heading-title h2 (matches the page <title> minus suffix).
    for h2 in soup.find_all("h2", class_=lambda c: c and "elementor-heading-title" in c):
        t = h2.get_text(" ", strip=True)
        if t:
            return t
    if soup.title and soup.title.string:
        return re.sub(r"\s*[-–]\s*Supermarket Club\s*$", "", soup.title.string).strip()
    return ""


def _extract_date_time(soup: BeautifulSoup) -> tuple:
    """Find the elementor text block holding 'D. <Month> YYYY HH:MM – ...'."""
    for el in soup.find_all(class_="elementor-widget-text-editor"):
        text = el.get_text(" ", strip=True)
        m = re.search(
            r"\b(\d{1,2})\.\s*([A-Za-zäöüÄÖÜ]+)\s+(20\d{2})\s+(\d{1,2}):(\d{2})",
            text,
        )
        if not m:
            continue
        day, month_word, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        hour, minute = int(m.group(4)), int(m.group(5))
        month = _EN_MONTHS.get(month_word) or _DE_MONTHS.get(month_word)
        if not month:
            continue
        try:
            iso = datetime(year, month, day).strftime("%Y-%m-%d")
        except ValueError:
            continue
        return iso, f"{hour:02d}:{minute:02d}"
    return "", ""


def _extract_lineup(soup: BeautifulSoup, title: str) -> str:
    """The second heading-title h2 carries the lineup (comma separated)."""
    headings = [
        h.get_text(" ", strip=True)
        for h in soup.find_all("h2", class_=lambda c: c and "elementor-heading-title" in c)
    ]
    headings = [h for h in headings if h]
    if len(headings) >= 2 and headings[0] == title:
        return headings[1][:300]
    return ""


def _extract_description(soup: BeautifulSoup, title: str, performers: str) -> str:
    """Pick the longest text-editor paragraph that's neither the date nor the lineup."""
    best = ""
    for el in soup.find_all(class_="elementor-widget-text-editor"):
        text = el.get_text(" ", strip=True)
        if not text or text == title or text == performers:
            continue
        if re.match(r"^\d{1,2}\.\s*[A-Za-zäöüÄÖÜ]+\s+20\d{2}\s+\d", text):
            continue
        if len(text) > len(best):
            best = text
    return best
