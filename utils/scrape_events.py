"""Debug CLI: walk every registered scraper and write the result to ``events.csv``.

Production ingestion runs through ``services/scraper.py`` (in-process scheduler);
this script exists only for ad-hoc parser debugging. It hits the network but
never touches the database.

Usage::

    python utils/scrape_events.py
    python utils/scrape_events.py --source ubwg     # one source only
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from typing import Dict, Iterable, List

# Allow running from project root without installing as a package.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.scrapers import SCRAPERS  # noqa: E402
from utils.scrapers.base import logger  # noqa: E402

CSV_FIELDS = [
    "source", "url", "title", "performers", "styles", "description",
    "start_date", "end_date", "doors_open", "start_time",
    "venue_name", "street_address", "city", "region", "postal_code",
    "ticket_price", "ticket_currency", "ticket_url",
    "organizer", "event_status",
]


def write_csv(events: Iterable[Dict[str, str]], filename: str) -> None:
    rows = list(events)
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", help="Limit scraping to a single source (e.g. ubwg, salzhaus)")
    p.add_argument("--out", default="instance/events.csv", help="Output CSV path")
    args = p.parse_args()

    plugins = SCRAPERS
    if args.source:
        if args.source not in SCRAPERS:
            sys.exit(f"Unknown source: {args.source}. Available: {', '.join(SCRAPERS)}")
        plugins = {args.source: SCRAPERS[args.source]}

    events: List[Dict[str, str]] = []
    for name, plugin in plugins.items():
        urls = plugin.get_event_urls()
        print(f"[{name}] {len(urls)} URLs", file=sys.stderr)
        for idx, url in enumerate(urls, 1):
            parsed = plugin.parse_event(url)
            if parsed:
                events.append(parsed)
            else:
                logger.warning("[%s] skipped %s", name, url)
            if idx % 50 == 0:
                print(f"[{name}] {idx}/{len(urls)}", file=sys.stderr)

    print(f"Writing {len(events)} events to {args.out}", file=sys.stderr)
    write_csv(events, args.out)
    print("Done", file=sys.stderr)


if __name__ == "__main__":
    main()
