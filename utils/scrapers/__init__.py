"""Per-source scraper plugins.

Each module exposes:
    SOURCE: str
    get_event_urls() -> list[str]
    parse_event(url: str) -> dict | None

The orchestrator in ``services/scraper.py`` iterates :data:`SCRAPERS` to drive
fetching/parsing without knowing about individual sites.
"""
from . import (
    ajz,
    badbonn,
    cave12,
    exil,
    gaskessel,
    isc,
    kaschemme,
    kaserne_basel,
    kraftfeld,
    kuppel,
    neubad,
    plaza,
    salzhaus,
    schneiderei,
    schuur,
    sedel,
    ubwg,
)

SCRAPERS = {m.SOURCE: m for m in (
    ubwg, salzhaus,
    exil, kraftfeld, kaschemme, schuur, kuppel, isc,
    gaskessel, schneiderei, kaserne_basel, cave12,
    sedel, badbonn, neubad, plaza, ajz,
)}

__all__ = ["SCRAPERS"]
