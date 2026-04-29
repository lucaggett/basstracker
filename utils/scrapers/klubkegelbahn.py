"""klubkegelbahn.ch event scraper (Luzern).

Klub Kegelbahn shares its CMS template with kaffee-kind.ch — same accordion
markup. We delegate to ``kaffee_kind._scrape`` to keep the parsing logic in
one place; only the SOURCE key, base URL, and venue address differ.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from . import kaffee_kind as _kk

SOURCE = "klubkegelbahn"

_BASE = "https://klubkegelbahn.ch"
_VENUE_NAME = "Klub Kegelbahn"
_VENUE_STREET = "Erlenmattstrasse 6"
_VENUE_CITY = "Luzern"
_VENUE_PLZ = "6004"
_VENUE_REGION = "LU"

_event_cache: Dict[str, dict] = {}


def get_event_urls() -> List[str]:
    return _kk._scrape(
        _BASE + "/", SOURCE, _VENUE_NAME, _VENUE_STREET,
        _VENUE_CITY, _VENUE_PLZ, _VENUE_REGION, _event_cache,
    )


def parse_event(url: str) -> Optional[Dict[str, str]]:
    return _event_cache.get(url)
