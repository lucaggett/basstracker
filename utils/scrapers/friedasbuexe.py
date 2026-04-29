"""friedasbuexe.ch event scraper (Zürich).

Frieda's Büxe is a small underground electronic venue at Friedaustrasse 23.
The site exposes a custom WP REST endpoint at ``/wp-json/friedas/v1/events``
that returns the full upcoming program as clean JSON: ``title``, ``dateSort``
(YYYY-MM-DD), ``doors`` (HH:MM), ``genre``, ``wohnzimmer`` + ``salon`` (lineup
arrays for the two rooms), ``desc``, ``ticketUrl``, ``url`` and a flyer URL.
We use the per-event ``url`` as the dedup key.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Dict, List, Optional

from utils import resolve_canton

from .base import fetch_json, logger

SOURCE = "friedasbuexe"

_API = "https://friedasbuexe.ch/wp-json/friedas/v1/events"
_VENUE_NAME = "Frieda's Büxe"
_VENUE_STREET = "Friedaustrasse 23"
_VENUE_CITY = "Zürich"
_VENUE_PLZ = "8003"
_VENUE_REGION = "ZH"

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    _event_cache.clear()
    data = fetch_json(_API)
    if not isinstance(data, list):
        return []
    urls: List[str] = []
    seen: set = set()
    today = date.today()
    for ev in data:
        if not isinstance(ev, dict):
            continue
        url = ev.get("url") or ""
        iso = ev.get("dateSort") or ""
        if not url or not iso:
            continue
        try:
            if datetime.strptime(iso, "%Y-%m-%d").date() < today:
                continue
        except ValueError:
            continue
        if url not in seen:
            seen.add(url)
            urls.append(url)
            _event_cache[url] = ev
    logger.info("Frieda's Büxe: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    ev = _event_cache.get(url)
    if not ev:
        return None

    iso = ev.get("dateSort") or ""
    if not iso:
        return None

    doors = ev.get("doors") or ""
    if doors and ":" in doors:
        h, m = doors.split(":", 1)
        try:
            start_time = f"{int(h):02d}:{int(m):02d}"
        except ValueError:
            start_time = ""
    else:
        start_time = ""

    performers = _join_lineup(ev.get("wohnzimmer"), ev.get("salon"))
    price = (ev.get("price") or "").strip().replace("--", "").rstrip(".")

    return {
        "source": SOURCE,
        "url": url,
        "title": (ev.get("title") or "").strip(),
        "performers": performers,
        "styles": (ev.get("genre") or "").strip(),
        "description": (ev.get("desc") or "").strip()[:2000],
        "start_date": iso,
        "end_date": iso,
        "doors_open": start_time,
        "start_time": start_time,
        "venue_name": _VENUE_NAME,
        "street_address": _VENUE_STREET,
        "city": _VENUE_CITY,
        "region": resolve_canton(_VENUE_REGION, _VENUE_CITY),
        "postal_code": _VENUE_PLZ,
        "ticket_price": price,
        "ticket_currency": "CHF" if price else "",
        "ticket_url": (ev.get("ticketUrl") or "").strip(),
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _join_lineup(*groups) -> str:
    names: List[str] = []
    for g in groups:
        if not isinstance(g, list):
            continue
        for n in g:
            if not isinstance(n, str):
                continue
            cleaned = n.replace(" ", " ").strip(" ,;")
            if cleaned and cleaned not in names:
                names.append(cleaned)
    return ", ".join(names)[:300]
