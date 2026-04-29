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
    friedasbuexe,
    gaskessel,
    hiveclub,
    isc,
    jurrecords,
    kaffee_kind,
    kaschemme,
    kaserne_basel,
    klubkegelbahn,
    kraftfeld,
    kuppel,
    maexzuerich,
    moods,
    neubad,
    plaza,
    ptrnet,
    rokklub,
    salzhaus,
    schneiderei,
    schuur,
    sedel,
    supermarket,
    ubwg,
)

SCRAPERS = {m.SOURCE: m for m in (
    ubwg, salzhaus,
    exil, kraftfeld, kaschemme, schuur, kuppel, isc,
    gaskessel, schneiderei, kaserne_basel, cave12,
    sedel, badbonn, neubad, plaza, ajz,
    kaffee_kind, klubkegelbahn, maexzuerich, rokklub,
    moods, jurrecords, ptrnet,
    supermarket, friedasbuexe, hiveclub,
)}

__all__ = ["SCRAPERS"]
