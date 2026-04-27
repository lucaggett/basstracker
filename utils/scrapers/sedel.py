"""sedel.ch event scraper (Luzern).

Sedel is a Lucerne venue (former prison). Events are listed on the homepage
as li.masonry-item elements. The listing gives title and URL; detail pages
provide ISO datetime (in a <time> element), genre tags, and description.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "sedel"

_BASE = "https://sedel.ch"
_VENUE_NAME = "Sedel"
_VENUE_STREET = "Schweighofstrasse 2"
_VENUE_CITY = "Luzern"
_VENUE_PLZ = "6003"
_VENUE_REGION = "LU"

_DE_MONTHS = {
    "januar": 1, "februar": 2, "märz": 3, "april": 4,
    "mai": 5, "juni": 6, "juli": 7, "august": 8,
    "september": 9, "oktober": 10, "november": 11, "dezember": 12,
}


def get_event_urls() -> List[str]:
    html = fetch_url(_BASE + "/")
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls: List[str] = []
    seen: set = set()
    for li in soup.find_all("li", class_="masonry-item"):
        for a in li.find_all("a", href=True):
            href = a["href"]
            if "/programm/" not in href:
                continue
            url = _BASE + href if href.startswith("/") else href
            if url not in seen:
                seen.add(url)
                urls.append(url)
            break  # one URL per item
    logger.info("Sedel: found %d event URLs", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    logger.info("Parsing Sedel event: %s", url)
    html = fetch_url(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")

    # Title from og:title, strip " | Sedel" suffix
    og_title = soup.find("meta", property="og:title")
    title = ""
    if og_title:
        title = re.sub(r"\s*\|\s*Sedel\s*$", "", og_title.get("content", ""), flags=re.I).strip()
    if not title:
        h1 = soup.find("h1") or soup.find("h2")
        title = h1.get_text(strip=True) if h1 else ""

    # Date and local time from <time> element
    time_el = soup.find("time")
    iso_date = start_time = ""
    if time_el:
        iso_date, start_time = _parse_time_el(time_el)

    if not iso_date:
        return None
    try:
        if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
            return None
    except ValueError:
        return None

    # Genre from field-node--field-stil-taxo
    style_div = soup.find("div", class_=lambda c: c and "field-node--field-stil-taxo" in c)
    styles = ""
    if style_div:
        styles = ", ".join(
            d.get_text(strip=True)
            for d in style_div.find_all("div", class_="field-item")
            if d.get_text(strip=True)
        )

    # Description from og:description or body field
    desc_meta = soup.find("meta", property="og:description")
    description = desc_meta.get("content", "").strip() if desc_meta else ""
    if not description:
        body_div = soup.find("div", class_=lambda c: c and "field-node--body" in c)
        if body_div:
            description = body_div.get_text(" ", strip=True)[:2000]

    # Organizer
    org_div = soup.find("div", class_=lambda c: c and "field-node--field-veranstalter" in c)
    organizer = ""
    if org_div:
        item = org_div.find("div", class_="field-item")
        organizer = item.get_text(strip=True) if item else ""

    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": "",
        "styles": styles,
        "description": description,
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
        "organizer": organizer,
        "event_status": "EventScheduled",
    }


def _parse_time_el(time_el) -> tuple:
    """Return (iso_date, local_time_str) from a <time> element.

    The datetime attribute is UTC ('2026-05-01T18:00:00Z'), while the
    visible text 'Fr. 1. Mai 2026 — 20:00' shows the local (Swiss) time.
    We use the date from the attribute and the clock from the display text.
    """
    dt_attr = time_el.get("datetime", "")
    text = time_el.get_text(strip=True)

    # Extract local time from display text: "... — HH:MM"
    time_m = re.search(r"[—\-]\s*(\d{1,2}):(\d{2})", text)
    local_time = f"{int(time_m.group(1)):02d}:{time_m.group(2)}" if time_m else ""

    # Date from ISO attribute (just the date portion, ignoring UTC offset)
    if dt_attr:
        date_m = re.match(r"(\d{4}-\d{2}-\d{2})", dt_attr)
        if date_m:
            return date_m.group(1), local_time

    # Fallback: parse German date text "Fr. 1. Mai 2026"
    m = re.search(r"(\d{1,2})\.\s+(\w+)\s+(\d{4})", text, re.I)
    if m:
        day, month_name, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        month = _DE_MONTHS.get(month_name)
        if month:
            try:
                iso = datetime(year, month, day).strftime("%Y-%m-%d")
                return iso, local_time
            except ValueError:
                pass

    return "", local_time
