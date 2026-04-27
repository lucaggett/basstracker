"""kraftfeld.ch event scraper.

Kraftfeld is a Winterthur cultural venue running the same WebZen CMS as
Salzhaus, but their pages embed a clean JSON-LD ``Event`` graph (in a
``@graph`` wrapper) — much nicer than scraping the body. We grab event URLs
from the sitemap (filtering ``/de/programm/<id>/`` to skip the ``museum/``
archive) and parse JSON-LD from each page.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, get_sitemap_event_urls, logger

SOURCE = "kraftfeld"

_BASE = "https://www.kraftfeld.ch"


def get_event_urls() -> List[str]:
    raw = get_sitemap_event_urls(f"{_BASE}/sitemap.xml", "/de/programm/")
    return [u for u in raw if re.search(r"/de/programm/\d+/", u) and "/museum/" not in u]


def parse_event(url: str) -> Optional[Dict[str, str]]:
    logger.info("Parsing Kraftfeld event: %s", url)
    html = fetch_url(url)
    if not html:
        return None
    event_data = _extract_event_jsonld(html)
    if not event_data:
        logger.warning("Kraftfeld: no Event JSON-LD on %s", url)
        return None

    start_iso, start_time = _split_iso(event_data.get("startDate"))
    end_iso, _ = _split_iso(event_data.get("endDate"))
    location = event_data.get("location") or {}
    address = location.get("address") or {}
    city = address.get("addressLocality") or ""
    region = resolve_canton(address.get("addressRegion") or "", city)

    description = _clean_html(event_data.get("description") or "")
    organizer = (event_data.get("organizer") or {}).get("name") or ""

    # JSON-LD doesn't carry tags/styles; pull genres from page H2/H3 if present.
    soup = BeautifulSoup(html, "html.parser")
    styles = _extract_styles(soup)

    return {
        "source": SOURCE,
        "url": url,
        "title": event_data.get("name") or "",
        "performers": "",
        "styles": styles,
        "description": description[:2000],
        "start_date": start_iso,
        "end_date": end_iso or start_iso,
        "doors_open": "",
        "start_time": start_time,
        "venue_name": location.get("name") or "KRAFTFELD",
        "street_address": address.get("streetAddress") or "",
        "city": city,
        "region": region,
        "postal_code": address.get("postalCode") or "",
        "ticket_price": "",
        "ticket_currency": "",
        "ticket_url": "",
        "organizer": organizer,
        "event_status": event_data.get("eventStatus") or "EventScheduled",
    }


def _extract_event_jsonld(html: str) -> Optional[dict]:
    for m in re.finditer(
        r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
        html, re.DOTALL,
    ):
        try:
            data = json.loads(m.group(1))
        except (json.JSONDecodeError, ValueError):
            continue
        graph = data.get("@graph") if isinstance(data, dict) else None
        candidates = graph or ([data] if isinstance(data, dict) else data or [])
        for entry in candidates:
            if isinstance(entry, dict) and entry.get("@type") == "Event":
                return entry
    return None


def _split_iso(value) -> tuple:
    if not value:
        return "", ""
    # e.g. "2026-05-09T13:00:00+02:00"
    m = re.match(r"(\d{4}-\d{2}-\d{2})(?:T(\d{2}:\d{2}))?", value)
    if not m:
        return "", ""
    return m.group(1), m.group(2) or ""


def _clean_html(html: str) -> str:
    text = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
    text = re.sub(r"&hellip;", "…", text)
    return re.sub(r"\s+", " ", text).strip()


def _extract_styles(soup: BeautifulSoup) -> str:
    """Kraftfeld lists each performer as its own H2 — we surface those as styles
    only if the H2 looks short enough to be a tag rather than an act name."""
    bits: List[str] = []
    for h in soup.find_all(["h2", "h3"]):
        t = h.get_text(" ", strip=True)
        if 0 < len(t) < 40 and any(c in t.lower() for c in (
            "techno", "house", "live", "dnb", "drum", "bass", "punk",
            "ambient", "noise", "experimental", "electro",
        )):
            bits.append(t)
    return ", ".join(dict.fromkeys(bits))[:200]
