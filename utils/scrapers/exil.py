"""exil.club event scraper.

Exil is a Zurich underground venue (Hardstrasse 245). Their site is built on
Shopify-flavoured templates: each event lives at ``/events/<slug>``. There's
no sitemap and no JSON-LD; we read the homepage to discover slugs, then parse
the detail page body. The lineup, date (``DD.MM.YY``) and start time live
inline in the description text.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "exil"

_BASE = "https://www.exil.club"
_VENUE_NAME = "EXIL"
_VENUE_STREET = "Hardstrasse 245"
_VENUE_CITY = "Zürich"
_VENUE_PLZ = "8005"
_VENUE_REGION = "ZH"


def get_event_urls() -> List[str]:
    home = fetch_url(_BASE + "/")
    if not home:
        return []
    paths = sorted(set(re.findall(r"/events/[a-zA-Z0-9][a-zA-Z0-9_\-]*", home)))
    return [_BASE + p for p in paths]


def parse_event(url: str) -> Optional[Dict[str, str]]:
    logger.info("Parsing Exil event: %s", url)
    html = fetch_url(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")

    title = _meta(soup, "og:title")
    if not title:
        # Fallback: use slug
        title = url.rstrip("/").rsplit("/", 1)[-1].replace("-", " ").title()

    body_text = soup.get_text(" ", strip=True)

    # Detail pages embed the full venue calendar; pin the date by matching
    # the title against its own row ("<title> DD.MM.YY <weekday>").
    iso_date = _extract_date_for_title(body_text, title)
    if not iso_date:
        logger.warning("Exil: no parsable date for %s", url)
        return None

    # The detail page also has a `Start: HH:MM Uhr` line in the bio block.
    start_time = _extract_start_time(body_text)
    price = _extract_price(body_text)
    description = _meta(soup, "og:description") or _extract_lede(soup)
    performers = _extract_lineup(body_text)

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
        "ticket_price": price,
        "ticket_currency": "CHF" if price else "",
        "ticket_url": "",
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _meta(soup: BeautifulSoup, prop: str) -> str:
    m = soup.find("meta", property=prop)
    return (m.get("content") or "").strip() if m else ""


def _extract_date_for_title(text: str, title: str) -> str:
    """Find the calendar row for *title* — pattern '<title> DD.MM.YY <weekday>'."""
    if not title:
        return ""
    # Escape regex metacharacters in title (e.g. "Choke mit ... & ...")
    pattern = re.compile(
        re.escape(title) + r"\s+(\d{1,2})\.(\d{1,2})\.(\d{2})\s+"
        r"(?:Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag|Mo|Di|Mi|Do|Fr|Sa|So)",
        re.IGNORECASE,
    )
    m = pattern.search(text)
    if not m:
        # Fallback: any DD.MM.YY in the text (may be wrong calendar row).
        m = re.search(r"\b(\d{1,2})\.(\d{1,2})\.(\d{2})\b", text)
        if not m:
            return ""
    day, month, yy = int(m.group(1)), int(m.group(2)), int(m.group(3))
    year = 2000 + yy if yy < 80 else 1900 + yy
    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def _extract_start_time(text: str) -> str:
    m = re.search(r"Start[:\s]*?(\d{1,2}):(\d{2})\s*Uhr", text, re.I)
    if m:
        return f"{int(m.group(1)):02d}:{m.group(2)}"
    # Fallback: first HH:MM that's after "23:" or similar in the lineup block
    m = re.search(r"\b(2[0-3]|1[6-9]):(\d{2})\b", text)
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else ""


def _extract_price(text: str) -> str:
    """Exil writes prices as 'tickets: ab NN.-' / 'ab NN.-'. The Shopify cart
    boilerplate also writes 'CHF 0' for an empty cart, so we exclusively
    look for the 'ab NN' form to avoid that false match."""
    m = re.search(r"\bab\s+([0-9]+(?:[.,][0-9]+)?)\.?-?", text, re.I)
    if not m:
        return ""
    val = m.group(1).replace(",", ".")
    return val if float(val) > 0 else ""


def _extract_lede(soup: BeautifulSoup) -> str:
    best = ""
    for p in soup.find_all("p"):
        t = p.get_text(" ", strip=True)
        if "Einlassregelung" in t or "Cart" in t or len(t) < 30:
            continue
        if len(t) > len(best):
            best = t
    return best


def _extract_lineup(text: str) -> str:
    # Lineup tends to follow the pattern "DJs:" or appears as time-slot lines
    m = re.search(r"DJs?:\s*([^\.]+?)(?:\s+Start|\s+tickets|\s+Einlass)", text)
    if m:
        return re.sub(r"\s+", " ", m.group(1).strip(", "))[:200]
    return ""
