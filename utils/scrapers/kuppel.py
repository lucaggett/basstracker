"""kuppel-basel.ch event scraper.

Kuppel is a Basel venue (Nachtigallenwäldeli). No JSON-LD, no sitemap. The
homepage at ``/programm`` lists every event slug — we walk the unique
``/programm/<slug>`` paths and parse each detail page. The body header
``"<Wkdy>, DD.MM.YYYY HH:MM"`` gives us the date + start time; the page
``<title>`` is the event name.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "kuppel"

_BASE = "https://kuppel-basel.ch"
_VENUE_NAME = "Kuppel"
_VENUE_STREET = "Binningerstrasse 14"
_VENUE_CITY = "Basel"
_VENUE_PLZ = "4051"
_VENUE_REGION = "BS"


def get_event_urls() -> List[str]:
    home = fetch_url(f"{_BASE}/programm")
    if not home:
        return []
    paths = sorted(set(re.findall(
        r'href=[\'"]([^\'"]*?/programm/[a-zA-Z0-9][^\'"]+)[\'"]', home,
    )))
    out: List[str] = []
    seen: set = set()
    for p in paths:
        if "/programm" not in p or p.endswith("/programm"):
            continue
        full = p if p.startswith("http") else _BASE + p
        if full in seen:
            continue
        seen.add(full)
        out.append(full)
    return out


def parse_event(url: str) -> Optional[Dict[str, str]]:
    logger.info("Parsing Kuppel event: %s", url)
    html = fetch_url(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")

    title_tag = soup.find("title")
    title = (title_tag.string or "").strip() if title_tag else ""

    text = soup.get_text(" ", strip=True)
    iso_date, start_time = _parse_date_and_time(text)
    if not iso_date:
        # Stale slug or page that's not an event detail.
        return None
    # Skip past events — homepage retains historical slugs back to 2024.
    try:
        if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
            return None
    except ValueError:
        pass

    desc_meta = soup.find("meta", attrs={"name": "description"})
    description = (desc_meta.get("content") or "").strip() if desc_meta else ""
    styles = _extract_genre_block(text)
    ticket_url = _find_ticket_url(soup)

    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": "",
        "styles": styles,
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
        "ticket_url": ticket_url,
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _parse_date_and_time(text: str) -> tuple:
    m = re.search(
        r"(?:Mo|Di|Mi|Do|Fr|Sa|So),?\s+(\d{1,2})\.(\d{1,2})\.(\d{4})\s+(\d{1,2}):(\d{2})",
        text,
    )
    if not m:
        return "", ""
    day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        iso = datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return "", ""
    return iso, f"{int(m.group(4)):02d}:{m.group(5)}"


def _extract_genre_block(text: str) -> str:
    """Genre tags appear right before the venue marker, e.g. 'Pop, indie Kuppel Sa,'."""
    m = re.search(r"\b([A-Za-zäöüÄÖÜ][\w\- ]*?(?:,\s*[A-Za-zäöüÄÖÜ][\w\- ]*)*?)\s+Kuppel\s+(?:Mo|Di|Mi|Do|Fr|Sa|So)", text)
    if not m:
        return ""
    raw = m.group(1)
    # Last 1–4 comma-separated tokens
    tokens = [t.strip() for t in raw.split(",")]
    return ", ".join(tokens[-4:])[:120]


def _find_ticket_url(soup: BeautifulSoup) -> str:
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "tickets.kuppel-basel.ch" in href or "/tickets" in href.lower():
            return href.split("?", 1)[0]
    return ""
