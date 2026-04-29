import json
import os
import threading
import time as time_module
from datetime import datetime

from models import db, Event, ScrapedEvent
from utils import clean_genre_tokens, clean_ticket_url, resolve_canton
from utils.scrapers import SCRAPERS

LAST_SCRAPE_FILE = os.path.join('instance', 'last_scrape.txt')
LAST_STATS_FILE = os.path.join('instance', 'last_scrape_stats.json')
SCRAPE_INTERVAL_HOURS = 72

_scrape_lock = threading.Lock()
_scrape_running = False
_scrape_progress = {'total': 0, 'processed': 0, 'started_at': None, 'phase': ''}


def get_last_scrape_time():
    try:
        with open(LAST_SCRAPE_FILE) as f:
            return datetime.fromisoformat(f.read().strip())
    except (FileNotFoundError, ValueError):
        return None


def set_last_scrape_time(dt):
    os.makedirs(os.path.dirname(LAST_SCRAPE_FILE), exist_ok=True)
    with open(LAST_SCRAPE_FILE, 'w') as f:
        f.write(dt.isoformat())


def get_last_scrape_stats():
    """Return per-source stats from the most recent run, or None if not yet run."""
    try:
        with open(LAST_STATS_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, ValueError, json.JSONDecodeError):
        return None


def _save_stats(stats):
    os.makedirs(os.path.dirname(LAST_STATS_FILE), exist_ok=True)
    tmp = LAST_STATS_FILE + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(stats, f, indent=2)
    os.replace(tmp, LAST_STATS_FILE)


def _empty_source_stat():
    return {
        'discovery_ok': None,
        'urls_found': 0,
        'new_urls': 0,
        'parse_attempts': 0,
        'parse_errors': 0,
        'imported': 0,
        'errors': [],
    }


def is_running():
    return _scrape_running


def get_progress():
    return dict(_scrape_progress)


def _get_known_urls():
    scraped_urls = {r.url for r in ScrapedEvent.query.with_entities(ScrapedEvent.url).all() if r.url}
    event_urls = {r.source_url for r in Event.query.with_entities(Event.source_url).filter(Event.source_url.isnot(None)).all()}
    return scraped_urls | event_urls


def _scrape_and_import(app):
    global _scrape_running, _scrape_progress
    started_at = datetime.now()
    stats = {
        'started_at': started_at.isoformat(),
        'finished_at': None,
        'sources': {name: _empty_source_stat() for name in SCRAPERS},
    }
    try:
        from scripts.import_scraped_events import parse_date, parse_time

        _scrape_progress = {
            'total': 0, 'processed': 0,
            'started_at': started_at.isoformat(),
            'phase': 'Discovering URLs',
        }

        # Phase 1: ask each plugin for its URL list, dedup against the DB.
        with app.app_context():
            known_urls = _get_known_urls()

        pending: list = []  # list of (plugin, url)
        for source_name, plugin in SCRAPERS.items():
            src = stats['sources'][source_name]
            try:
                urls = plugin.get_event_urls()
                src['discovery_ok'] = True
            except Exception as e:
                app.logger.exception("Failed to fetch URL list for source=%s", source_name)
                src['discovery_ok'] = False
                src['errors'].append({'phase': 'discovery', 'url': '', 'message': repr(e)[:300]})
                continue
            src['urls_found'] = len(urls)
            new_urls = [u for u in urls if u and u not in known_urls]
            src['new_urls'] = len(new_urls)
            app.logger.info(
                "Scrape %s: %d total URLs, %d new after dedup",
                source_name, len(urls), len(new_urls),
            )
            for url in new_urls:
                pending.append((plugin, url))

        _scrape_progress['total'] = len(pending)
        _scrape_progress['phase'] = 'Scraping events'

        # Phase 2: parse each pending event.
        events: list = []
        for plugin, url in pending:
            src = stats['sources'][plugin.SOURCE]
            src['parse_attempts'] += 1
            try:
                parsed = plugin.parse_event(url)
            except Exception as e:
                app.logger.exception("Parse failed for %s url=%s", plugin.SOURCE, url)
                parsed = None
                src['parse_errors'] += 1
                src['errors'].append({'phase': 'parse', 'url': url, 'message': repr(e)[:300]})
            if parsed:
                events.append(parsed)
            else:
                # Returning None without raising counts as a soft parse miss.
                if not src['errors'] or src['errors'][-1].get('url') != url:
                    src['parse_errors'] += 1
                    src['errors'].append({'phase': 'parse', 'url': url, 'message': 'parse_event returned None'})
            _scrape_progress['processed'] += 1

        # Phase 3: import to DB. Re-check known_urls in case a concurrent run added some.
        _scrape_progress['phase'] = 'Importing to database'
        with app.app_context():
            known_urls_now = _get_known_urls()
            count = 0
            for row in events:
                url = row.get('url')
                if url and url in known_urls_now:
                    continue
                source = row.get('source')
                raw_styles = row.get('styles') or ''
                region = resolve_canton(row.get('region') or '', row.get('city') or '')
                cleaned_styles = ', '.join(clean_genre_tokens(raw_styles)) or None
                cleaned_ticket_url = clean_ticket_url(row.get('ticket_url'), source)
                scraped = ScrapedEvent(
                    source=source,
                    url=url,
                    title=row.get('title'),
                    performers=row.get('performers'),
                    styles=cleaned_styles,
                    description=row.get('description'),
                    start_date=parse_date(row.get('start_date') or ''),
                    end_date=parse_date(row.get('end_date') or ''),
                    doors_open=parse_time(row.get('doors_open') or ''),
                    start_time=parse_time(row.get('start_time') or ''),
                    venue_name=row.get('venue_name'),
                    street_address=row.get('street_address'),
                    city=row.get('city'),
                    region=region,
                    postal_code=row.get('postal_code'),
                    ticket_price=row.get('ticket_price'),
                    ticket_currency=row.get('ticket_currency'),
                    ticket_url=cleaned_ticket_url,
                    organizer=row.get('organizer'),
                    event_status=row.get('event_status'),
                )
                db.session.add(scraped)
                if source in stats['sources']:
                    stats['sources'][source]['imported'] += 1
                count += 1
            db.session.commit()
            app.logger.info("Scrape complete: imported %d new events", count)
        set_last_scrape_time(datetime.now())
    except Exception as e:
        app.logger.exception("Scrape failed")
        stats.setdefault('fatal_error', repr(e)[:500])
    finally:
        stats['finished_at'] = datetime.now().isoformat()
        try:
            _save_stats(stats)
        except Exception:
            app.logger.exception("Failed to persist scrape stats")
        with _scrape_lock:
            _scrape_running = False


def _auto_scheduler(app):
    global _scrape_running
    while True:
        last = get_last_scrape_time()
        if last is None:
            wait = 0
        else:
            elapsed = (datetime.now() - last).total_seconds()
            wait = max(0, SCRAPE_INTERVAL_HOURS * 3600 - elapsed)
        if wait > 0:
            time_module.sleep(wait)
        with _scrape_lock:
            if _scrape_running:
                time_module.sleep(300)
                continue
            _scrape_running = True
        _scrape_and_import(app)
        time_module.sleep(SCRAPE_INTERVAL_HOURS * 3600)


def start_auto_scheduler(app):
    thread = threading.Thread(target=_auto_scheduler, args=(app,), daemon=True, name='scrape-scheduler')
    thread.start()
    return thread
