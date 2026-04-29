"""moods.ch event scraper (Zürich).

Jazzclub Moods is a Zürich venue with a wider booking than the name suggests.
The /programm listing renders all upcoming dates as ``<a href="/programm/
<slug>-YYYY-MM-DD">`` links. Each detail page is a Next.js app, but the SSR'd
``<head>`` carries enough Open Graph metadata to recover title, description,
and ``og:start_time`` (an ISO timestamp). We use that for the structured
fields and fall back to the slug's date suffix when ``og:start_time`` is
missing.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "moods"

_BASE = "https://www.moods.ch"
_LISTING = _BASE + "/programm"
_VENUE_NAME = "Moods"
_VENUE_STREET = "Schiffbaustrasse 6"
_VENUE_CITY = "Zürich"
_VENUE_PLZ = "8005"
_VENUE_REGION = "ZH"

_SLUG_DATE = re.compile(r"-(\d{4})-(\d{2})-(\d{2})$")


def get_event_urls() -> List[str]:
    html = fetch_url(_LISTING)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls: List[str] = []
    seen: set = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith("/programm/"):
            continue
        if href in ("/programm", "/programm/"):
            continue
        slug = href.rstrip("/").rsplit("/", 1)[-1]
        m = _SLUG_DATE.search(slug)
        if not m:
            continue
        iso_date = _ymd_or_empty(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if not iso_date:
            continue
        try:
            if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
                continue
        except ValueError:
            continue
        url = _BASE + href if href.startswith("/") else href
        if url not in seen:
            seen.add(url)
            urls.append(url)
    logger.info("Moods: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    logger.info("Parsing Moods event: %s", url)
    html = fetch_url(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")

    def og(prop: str) -> str:
        tag = soup.find("meta", property=prop)
        return tag.get("content", "").strip() if tag else ""

    title = og("og:title")
    description = og("og:description")
    start_iso = og("og:start_time")
    end_iso = og("og:end_time")

    iso_date, start_time = _split_iso(start_iso)
    end_date, _ = _split_iso(end_iso)
    if not iso_date:
        # Fallback to date encoded in slug
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        m = _SLUG_DATE.search(slug)
        if m:
            iso_date = _ymd_or_empty(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if not iso_date:
        return None

    return {
        "source": SOURCE,
        "url": url,
        "title": title or _slug_title(url),
        "performers": "",
        "styles": "",
        "description": description[:2000],
        "start_date": iso_date,
        "end_date": end_date or iso_date,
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


def _split_iso(value: str) -> tuple:
    if not value:
        return "", ""
    m = re.match(r"(\d{4}-\d{2}-\d{2})(?:T(\d{2}:\d{2}))?", value)
    if not m:
        return "", ""
    return m.group(1), m.group(2) or ""


def _ymd_or_empty(y: int, m: int, d: int) -> str:
    try:
        return datetime(y, m, d).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def _slug_title(url: str) -> str:
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    slug = _SLUG_DATE.sub("", slug)
    return slug.replace("-", " ").title()
