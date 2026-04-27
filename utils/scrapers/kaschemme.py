"""kaschemme.ch event scraper.

Kaschemme is a Basel underground/bass venue on Squarespace. Each event page
embeds a JSON-LD ``Event`` (with start/end timestamps and a single ``location``
string in the format ``"Street\\nCity, REGION, ZIP\\nCountry"``). We crawl
the sitemap for ``/programm/<...>`` URLs and dedupe past events by date.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, get_sitemap_event_urls, logger

SOURCE = "kaschemme"

_BASE = "https://www.kaschemme.ch"


def get_event_urls() -> List[str]:
    """Return Kaschemme event URLs whose path-depth indicates a detail page.

    The sitemap mixes the listing page (``/programm``) with detail pages like
    ``/programm/2026/5/13/<slug>`` and ``/programm/2605/<slug>``; require ≥4
    path segments after the host, and skip the literal ``/programm`` index.
    """
    raw = get_sitemap_event_urls(f"{_BASE}/sitemap.xml", "/programm/")
    return [u for u in raw if u.count("/") >= 5 and not u.endswith("/programm")]


def parse_event(url: str) -> Optional[Dict[str, str]]:
    logger.info("Parsing Kaschemme event: %s", url)
    html = fetch_url(url)
    if not html:
        return None
    event_data = _extract_event_jsonld(html)
    if not event_data:
        return None

    start_iso, start_time = _split_iso(event_data.get("startDate"))
    end_iso, _ = _split_iso(event_data.get("endDate"))
    if not start_iso:
        return None
    # Skip events that have already passed (Squarespace sitemap retains old slugs)
    try:
        if datetime.strptime(start_iso, "%Y-%m-%d").date() < date.today():
            return None
    except ValueError:
        pass

    venue, street, city, region, plz = _parse_location(event_data.get("location"))
    soup = BeautifulSoup(html, "html.parser")
    description = _meta(soup, "og:description") or _extract_description_block(soup)

    return {
        "source": SOURCE,
        "url": url,
        "title": _strip_venue_suffix(event_data.get("name") or ""),
        "performers": "",
        "styles": "",
        "description": description[:2000],
        "start_date": start_iso,
        "end_date": end_iso or start_iso,
        "doors_open": "",
        "start_time": start_time,
        "venue_name": venue or "Kaschemme",
        "street_address": street,
        "city": city or "Basel",
        "region": resolve_canton(region or "BS", city or "Basel"),
        "postal_code": plz,
        "ticket_price": "",
        "ticket_currency": "",
        "ticket_url": "",
        "organizer": "",
        "event_status": "EventScheduled",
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
        if isinstance(data, dict) and data.get("@type") == "Event":
            return data
    return None


def _split_iso(value) -> tuple:
    if not value:
        return "", ""
    m = re.match(r"(\d{4}-\d{2}-\d{2})(?:T(\d{2}:\d{2}))?", value)
    if not m:
        return "", ""
    return m.group(1), m.group(2) or ""


def _parse_location(loc) -> tuple:
    if not isinstance(loc, dict):
        return "", "", "", "", ""
    name = loc.get("name") or ""
    raw = loc.get("address") or ""
    if not raw:
        return name, "", "", "", ""
    # "Muttenzerweg\nBasel, BS, 4052\nSchweiz"
    lines = [p.strip() for p in raw.split("\n") if p.strip()]
    street = lines[0] if lines else ""
    city = region = plz = ""
    if len(lines) >= 2:
        parts = [p.strip() for p in lines[1].split(",")]
        if parts:
            city = parts[0]
        if len(parts) >= 2:
            region = parts[1]
        if len(parts) >= 3:
            plz = parts[2]
    return name, street, city, region, plz


def _meta(soup: BeautifulSoup, prop: str) -> str:
    m = soup.find("meta", property=prop)
    return (m.get("content") or "").strip() if m else ""


def _strip_venue_suffix(name: str) -> str:
    """Squarespace appends ' — Kaschemme' to og:title; drop it."""
    return re.sub(r"\s*[—\-]\s*Kaschemme\s*$", "", name).strip()


def _extract_description_block(soup: BeautifulSoup) -> str:
    """Squarespace events render their lede inside a ``.sqs-block-html`` div."""
    for div in soup.find_all("div", class_=lambda c: c and "sqs-block-html" in c):
        t = div.get_text(" ", strip=True)
        if len(t) > 60:
            return t
    return ""
