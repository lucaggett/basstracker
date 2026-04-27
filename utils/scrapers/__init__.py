"""Per-source scraper plugins.

Each module exposes:
    SOURCE: str
    get_event_urls() -> list[str]
    parse_event(url: str) -> dict | None

The orchestrator in ``services/scraper.py`` iterates :data:`SCRAPERS` to drive
fetching/parsing without knowing about individual sites.
"""
from . import (
    exil,
    isc,
    kaschemme,
    kraftfeld,
    kuppel,
    salzhaus,
    schuur,
    ubwg,
)

SCRAPERS = {m.SOURCE: m for m in (
    ubwg, salzhaus,
    exil, kraftfeld, kaschemme, schuur, kuppel, isc,
)}

__all__ = ["SCRAPERS"]
