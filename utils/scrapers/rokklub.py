"""rokklub.ch event scraper (Luzern).

ROK Klub is a Lucerne house/techno venue. The /programm page lists each event
as a ``/programm/<TitleSlug>DD-MM-YYYY-<id>`` link. The slug embeds the event
date directly, so we extract everything from the URL and visit each detail
page only for the title, time and description. ``og:title`` and the ``h1``
both carry the title; an ``h2`` gives ``<weekday> DD - HH:MM``.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Dict, List, Optional

from bs4 import BeautifulSoup

from utils import resolve_canton

from .base import fetch_url, logger

SOURCE = "rokklub"

_BASE = "https://www.rokklub.ch"
_LISTING = _BASE + "/programm"
_VENUE_NAME = "ROK Klub"
_VENUE_STREET = "Industriestrasse 9"
_VENUE_CITY = "Luzern"
_VENUE_PLZ = "6005"
_VENUE_REGION = "LU"

_DATE_IN_URL = re.compile(r"(\d{2})-(\d{2})-(\d{4})-\d+/?$")


def get_event_urls() -> List[str]:
    html = fetch_url(_LISTING)
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    urls: List[str] = []
    seen: set = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not href.startswith("/programm/") or href == "/programm" or href == "/programm/":
            continue
        if not _DATE_IN_URL.search(href):
            continue
        url = _BASE + href if href.startswith("/") else href
        iso_date = _date_from_url(url)
        if not iso_date:
            continue
        try:
            if datetime.strptime(iso_date, "%Y-%m-%d").date() < date.today():
                continue
        except ValueError:
            continue
        if url not in seen:
            seen.add(url)
            urls.append(url)
    logger.info("ROK Klub: found %d upcoming events", len(urls))
    return urls


def parse_event(url: str) -> Optional[Dict[str, str]]:
    iso_date = _date_from_url(url)
    if not iso_date:
        return None
    logger.info("Parsing ROK Klub event: %s", url)
    html = fetch_url(url)
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")

    title = ""
    h1 = soup.find("h1")
    if h1:
        title = h1.get_text(" ", strip=True)
    if not title:
        og = soup.find("meta", property="og:titel") or soup.find("meta", property="og:title")
        if og:
            title = re.sub(r"\s*\|\s*ROK Klub\s*$", "", og.get("content", ""), flags=re.I).strip()

    start_time = ""
    h2 = soup.find("h2")
    if h2:
        m = re.search(r"(\d{1,2}):(\d{2})", h2.get_text(" ", strip=True))
        if m:
            start_time = f"{int(m.group(1)):02d}:{m.group(2)}"

    description = ""
    # Pull description paragraphs sitting between the title and the contact form.
    body = soup.find("body")
    if body:
        paras = []
        for p in body.find_all("p"):
            txt = p.get_text(" ", strip=True)
            if not txt or "Vorname" in txt or "E-Mail" in txt:
                continue
            paras.append(txt)
        description = " ".join(paras[:6])[:2000]

    return {
        "source": SOURCE,
        "url": url,
        "title": title,
        "performers": "",
        "styles": "",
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
        "organizer": "",
        "event_status": "EventScheduled",
    }


def _date_from_url(url: str) -> str:
    m = _DATE_IN_URL.search(url)
    if not m:
        return ""
    day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return ""
