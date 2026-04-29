"""ptrnet.ch event scraper (Genève).

Post Tenebras Rock is a Geneva concert booker (rock / experimental) hosting
events at the Usine and Cave 12. The /evenement/ listing renders each event
as a ``div.evenement`` block whose text is ``TITLE GENRE <weekday-fr> <day>
<month-fr>``. Detail page URLs are stable (``/evenement/<slug>/``); we extract
date + title from the listing and skip detail-page parsing entirely.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "ptrnet"

_BASE = "https://ptrnet.ch"
_LISTING = _BASE + "/evenement/"
_VENUE_NAME = "Post Tenebras Rock"
_VENUE_STREET = "Place des Volontaires 4"  # L'Usine
_VENUE_CITY = "Genève"
_VENUE_PLZ = "1204"
_VENUE_REGION = "GE"

_FR_MONTHS = {
    "jan": 1, "janvier": 1, "fev": 2, "fév": 2, "février": 2, "fevrier": 2,
    "mar": 3, "mars": 3, "avr": 4, "avril": 4, "mai": 5,
    "jun": 6, "juin": 6, "jul": 7, "juil": 7, "juillet": 7,
    "aou": 8, "aoû": 8, "août": 8, "aout": 8,
    "sep": 9, "sept": 9, "septembre": 9,
    "oct": 10, "octobre": 10, "nov": 11, "novembre": 11,
    "dec": 12, "déc": 12, "décembre": 12, "decembre": 12,
}

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    _event_cache.clear()
    html = fetch_url(_LISTING)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")

    urls: List[str] = []
    seen: set = set()
    for div in soup.select(".type-evenement"):
        # Anchor either wraps the article or sits inside it.
        a = div.find_parent("a", href=True) or div.find("a", href=True)
        if not a:
            continue
        href = a["href"]
        m = re.search(r"/evenement/([^/]+)/$", href)
        if not m:
            continue
        url = href if href.startswith("http") else _BASE + href
        text = div.get_text(" ", strip=True)
        iso_date = _parse_fr_date(text)
        if not iso_date:
            continue
        try:
            if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
                continue
        except ValueError:
            continue

        title, styles = _split_title_styles(text)
        _event_cache[url] = {
            "title": title,
            "styles": styles,
            "iso_date": iso_date,
        }
        if url not in seen:
            seen.add(url)
            urls.append(url)
    logger.info("PTR: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    cached = _event_cache.get(url)
    if not cached:
        return None
    return {
        "source": SOURCE,
        "url": url,
        "title": cached["title"],
        "performers": "",
        "styles": cached["styles"],
        "description": "",
        "start_date": cached["iso_date"],
        "end_date": cached["iso_date"],
        "doors_open": "",
        "start_time": "",
        "venue_name": _VENUE_NAME,
        "street_address": _VENUE_STREET,
        "city": _VENUE_CITY,
        "region": resolve_canton(_VENUE_REGION, _VENUE_CITY),
        "postal_code": _VENUE_PLZ,
        "ticket_price": "",
        "ticket_currency": "",
        "ticket_url": "",
        "organizer": "Post Tenebras Rock",
        "event_status": "EventScheduled",
    }


def _parse_fr_date(text: str) -> str:
    """Find a French weekday + day + month token (year inferred)."""
    text_norm = text.replace("\xad", "")  # soft hyphens used heavily on PTR
    m = re.search(
        r"\b(?:lun|mar|mer|jeu|ven|sam|dim)\.?\s*(\d{1,2})\s+([a-zà-öø-ÿ]+)\b",
        text_norm, flags=re.I,
    )
    if not m:
        return ""
    day = int(m.group(1))
    month = _FR_MONTHS.get(m.group(2).lower())
    if not month:
        return ""
    year = _infer_year(month, day)
    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def _infer_year(month: int, day: int) -> int:
    """Listing strings carry no year — assume the next occurrence."""
    today = date.today()
    candidate = date(today.year, month, day)
    if candidate < today:
        return today.year + 1
    return today.year


def _split_title_styles(text: str) -> tuple:
    """Strip date suffix, then split off a trailing genre line if any."""
    text_norm = text.replace("\xad", "")
    text_norm = re.sub(
        r"\s*\b(?:lun|mar|mer|jeu|ven|sam|dim)\.?\s*\d{1,2}\s+[a-zà-öø-ÿ]+\b.*$",
        "", text_norm, flags=re.I,
    ).strip()
    # Heuristic: a single short trailing line that doesn't contain '[' is the genre tag.
    parts = [p.strip() for p in re.split(r"\s{2,}|\s—\s", text_norm) if p.strip()]
    if len(parts) >= 2 and len(parts[-1]) < 60 and "[" not in parts[-1]:
        return " ".join(parts[:-1]), parts[-1]
    return text_norm, ""
