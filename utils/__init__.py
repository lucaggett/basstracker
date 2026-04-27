"""Shared utilities for basstracker."""
import re

# ---------------------------------------------------------------------------
# Canton normalisation
# ---------------------------------------------------------------------------

_VALID_CODES = {
    'AG', 'AI', 'AR', 'BE', 'BL', 'BS', 'FR', 'GE', 'GL', 'GR',
    'JU', 'LU', 'NE', 'NW', 'OW', 'SG', 'SH', 'SO', 'SZ', 'TG',
    'TI', 'UR', 'VD', 'VS', 'ZG', 'ZH',
}

# Maps lowercase full/alternative canton names → 2-letter code.
# Covers German, French, and Italian names plus common variants.
_CANTON_NAME_TO_CODE = {
    # German
    'aargau': 'AG',
    'appenzell ausserrhoden': 'AR',
    'appenzell a.rh.': 'AR',
    'appenzell a.-rh.': 'AR',
    'appenzell innerrhoden': 'AI',
    'appenzell i.rh.': 'AI',
    'appenzell i.-rh.': 'AI',
    'basel-landschaft': 'BL',
    'basel landschaft': 'BL',
    'baselland': 'BL',
    'basel-stadt': 'BS',
    'basel stadt': 'BS',
    'bern': 'BE',
    'freiburg': 'FR',
    'genf': 'GE',
    'glarus': 'GL',
    'graubünden': 'GR',
    'graubunden': 'GR',
    'grisons': 'GR',
    'jura': 'JU',
    'luzern': 'LU',
    'nidwalden': 'NW',
    'obwalden': 'OW',
    'schaffhausen': 'SH',
    'schwyz': 'SZ',
    'solothurn': 'SO',
    'st. gallen': 'SG',
    'st gallen': 'SG',
    'saint-gallen': 'SG',
    'thurgau': 'TG',
    'tessin': 'TI',
    'uri': 'UR',
    'waadt': 'VD',
    'wallis': 'VS',
    'zug': 'ZG',
    'zürich': 'ZH',
    'zurich': 'ZH',
    # French
    'argovie': 'AG',
    'appenzell rhodes-extérieures': 'AR',
    'appenzell rhodes-intérieures': 'AI',
    'bâle-campagne': 'BL',
    'bale-campagne': 'BL',
    'bâle-ville': 'BS',
    'bale-ville': 'BS',
    'berne': 'BE',
    'fribourg': 'FR',
    'genève': 'GE',
    'geneve': 'GE',
    'glaris': 'GL',
    'grisons': 'GR',
    'lucerne': 'LU',
    'neuchâtel': 'NE',
    'neuchatel': 'NE',
    'nidwald': 'NW',
    'obwald': 'OW',
    'saint-gall': 'SG',
    'schaffhouse': 'SH',
    'soleure': 'SO',
    'thurgovie': 'TG',
    'tessin': 'TI',
    'ticino': 'TI',
    'uri': 'UR',
    'vaud': 'VD',
    'valais': 'VS',
    'zoug': 'ZG',
    # Italian
    'argovia': 'AG',
    'appenzello esterno': 'AR',
    'appenzello interno': 'AI',
    'basilea campagna': 'BL',
    'basilea città': 'BS',
    'berna': 'BE',
    'friburgo': 'FR',
    'ginevra': 'GE',
    'glarona': 'GL',
    'grigioni': 'GR',
    'gura': 'JU',
    'lucerna': 'LU',
    'nidvaldo': 'NW',
    'obvaldo': 'OW',
    'sciaffusa': 'SH',
    'svitto': 'SZ',
    'soletta': 'SO',
    'san gallo': 'SG',
    'turgovia': 'TG',
    'uri': 'UR',
    'valdo': 'VD',
    'vallese': 'VS',
    'zugo': 'ZG',
}

# Maps lowercase city name → canton code for the most common Swiss cities.
# Used as a last-resort fallback when the region field is empty.
_CITY_TO_CANTON = {
    'aarau': 'AG',
    'altdorf': 'UR',
    'appenzell': 'AI',
    'arbon': 'TG',
    'arlesheim': 'BL',
    'arth': 'SZ',
    'arth-goldau': 'SZ',
    'arth goldau': 'SZ',
    'arth - goldau': 'SZ',
    'baar': 'ZG',
    'basel': 'BS',
    'bellinzona': 'TI',
    'bern': 'BE',
    'berne': 'BE',
    'bettlach': 'SO',
    'biel': 'BE',
    'bienne': 'BE',
    'brig': 'VS',
    'brugg': 'AG',
    'buchs': 'SG',
    'bulle': 'FR',
    'burgdorf': 'BE',
    'chur': 'GR',
    'davos': 'GR',
    'delémont': 'JU',
    'delemont': 'JU',
    'diessenhofen': 'TG',
    'dietikon': 'ZH',
    'dübendorf': 'ZH',
    'dubendorf': 'ZH',
    'emmen': 'LU',
    'flawil': 'SG',
    'frauenfeld': 'TG',
    'freiburg': 'FR',
    'fribourg': 'FR',
    'frenkendorf': 'BL',
    'genève': 'GE',
    'geneve': 'GE',
    'geneva': 'GE',
    'genf': 'GE',
    'glarus': 'GL',
    'gossau': 'SG',
    'grenchen': 'SO',
    'herisau': 'AR',
    'horgen': 'ZH',
    'horw': 'LU',
    'illnau': 'ZH',
    'illnau-effretikon': 'ZH',
    'ittigen': 'BE',
    'kloten': 'ZH',
    'kreuzlingen': 'TG',
    'köniz': 'BE',
    'koniz': 'BE',
    'kriens': 'LU',
    'küsnacht': 'ZH',
    'küssnacht': 'SZ',
    'kussnacht': 'SZ',
    'la chaux-de-fonds': 'NE',
    'langenthal': 'BE',
    'lancy': 'GE',
    'lausanne': 'VD',
    'lenzburg': 'AG',
    'liestal': 'BL',
    'locarno': 'TI',
    'lugano': 'TI',
    'luzern': 'LU',
    'lucerne': 'LU',
    'männedorf': 'ZH',
    'mannedorf': 'ZH',
    'martigny': 'VS',
    'meyrin': 'GE',
    'monthey': 'VS',
    'morges': 'VD',
    'münchenbuchsee': 'BE',
    'münsingen': 'BE',
    'münchenbuchsee': 'BE',
    'münchenbuchsee': 'BE',
    'naters': 'VS',
    'naters': 'VS',
    'neftenbach': 'ZH',
    'neuchâtel': 'NE',
    'neuchatel': 'NE',
    'niederurnen': 'GL',
    'nyon': 'VD',
    'oberwil': 'BL',
    'oftringen': 'AG',
    'olten': 'SO',
    'onex': 'GE',
    'opfikon': 'ZH',
    'pfäffikon': 'SZ',
    'pfaffikon': 'SZ',
    'pratteln': 'BL',
    'rapperswil': 'SG',
    'rapperswil-jona': 'SG',
    'regensdorf': 'ZH',
    'reinach': 'BL',
    'rheinfelden': 'AG',
    'riehen': 'BS',
    'romanshorn': 'TG',
    'rorschach': 'SG',
    'rüti': 'ZH',
    'ruti': 'ZH',
    'sarnen': 'OW',
    'schaffhausen': 'SH',
    'schlieren': 'ZH',
    'schwyz': 'SZ',
    'sierre': 'VS',
    'sion': 'VS',
    'sitten': 'VS',
    'solothurn': 'SO',
    'spiez': 'BE',
    'spreitenbach': 'AG',
    'stans': 'NW',
    'st. gallen': 'SG',
    'st gallen': 'SG',
    'st.gallen': 'SG',
    'thun': 'BE',
    'thalwil': 'ZH',
    'uster': 'ZH',
    'visp': 'VS',
    'volketswil': 'ZH',
    'volketswill': 'ZH',
    'wädenswil': 'ZH',
    'wadenswil': 'ZH',
    'weinfelden': 'TG',
    'wettingen': 'AG',
    'wil': 'SG',
    'winterthur': 'ZH',
    'wollerau': 'SZ',
    'wünnewil': 'FR',
    'yverdon-les-bains': 'VD',
    'yverdon': 'VD',
    'zollikon': 'ZH',
    'zug': 'ZG',
    'zürich': 'ZH',
    'zurich': 'ZH',
    'zwingen': 'BL',
}


def normalise_canton(value: str) -> str:
    """Normalise a canton value to its 2-letter ISO 3166-2:CH code.

    Accepts:
    - already-correct 2-letter codes (any case)  → uppercased
    - full canton names in German, French, or Italian → code
    - leading/trailing whitespace                 → stripped first

    Returns the original value unchanged if no match is found.
    """
    if not value:
        return value
    stripped = value.strip()
    upper = stripped.upper()
    if upper in _VALID_CODES:
        return upper
    lower = stripped.lower()
    return _CANTON_NAME_TO_CODE.get(lower, stripped)


def infer_canton_from_city(city: str) -> str:
    """Attempt to infer a canton code from a city name.

    The city string may be prefixed with a Swiss postal code
    (e.g. ``"8005 Zürich"``); this is stripped before lookup.

    Returns an empty string if no match can be found.
    """
    if not city:
        return ''
    # Strip a leading 4-digit PLZ
    city_clean = re.sub(r'^\d{4}\s+', '', city.strip())
    return _CITY_TO_CANTON.get(city_clean.lower(), '')


def resolve_canton(region: str, city: str) -> str:
    """Return the best-effort 2-letter canton code.

    First tries to normalise the *region* field directly.  If that
    produces nothing useful (empty or unchanged non-code value), falls
    back to inferring from the *city* name.
    """
    candidate = normalise_canton(region or '')
    if candidate and candidate.upper() in _VALID_CODES:
        return candidate
    return infer_canton_from_city(city or '') or candidate


# ---------------------------------------------------------------------------
# Genre taxonomy
# ---------------------------------------------------------------------------

# Event-format descriptors that appear in source style fields but are not
# musical genres. Stripped before mapping to a parent genre.
_GENRE_NOISE = {
    'concert', 'konzert', 'live music',
    'club', 'festival', 'party', 'workshop', 'performance',
    'theatre', 'theater', 'movie', 'outdoor', 'free', 'covers',
    'unbekannt', 'unknown',
    # Salzhaus' internal event-type categories — not genres.
    'spass', 'divers', 'ü16', 'u16',
}

# Parent genres in the order they should appear in UI listings.
PARENT_GENRES_ORDER = [
    'Bass / Dubstep',
    'DnB',
    'Breakcore / Breakbeat',
    'Garage / UKG',
    'Experimental / Noise / IDM',
    'Hyperpop / Glitch',
    'EBM / Industrial',
    'Live Electronic',
    'Other',
]

# Sub-genre → parent genre. Keys are lowercased.
_GENRE_PARENT_MAP = {
    # Bass / Dubstep
    'bass': 'Bass / Dubstep',
    'bass music': 'Bass / Dubstep',
    'dubstep': 'Bass / Dubstep',
    'deep dubstep': 'Bass / Dubstep',
    'riddim': 'Bass / Dubstep',
    'future bass': 'Bass / Dubstep',
    'trap': 'Bass / Dubstep',
    'wave': 'Bass / Dubstep',
    'colour bass': 'Bass / Dubstep',
    'color bass': 'Bass / Dubstep',
    'bassline': 'Bass / Dubstep',

    # DnB
    'dnb': 'DnB',
    'd&b': 'DnB',
    'drum and bass': 'DnB',
    'drum & bass': 'DnB',
    'jungle': 'DnB',
    'neurofunk': 'DnB',
    'neuro': 'DnB',
    'liquid': 'DnB',
    'liquid dnb': 'DnB',
    'jump up': 'DnB',
    'jumpup': 'DnB',
    'rollers': 'DnB',
    'halftime': 'DnB',

    # Breakcore / Breakbeat
    'breakcore': 'Breakcore / Breakbeat',
    'breakbeat': 'Breakcore / Breakbeat',
    'breaks': 'Breakcore / Breakbeat',
    'mashcore': 'Breakcore / Breakbeat',
    'memecore': 'Breakcore / Breakbeat',
    'raggacore': 'Breakcore / Breakbeat',
    'amen': 'Breakcore / Breakbeat',
    'jungle terror': 'Breakcore / Breakbeat',

    # Garage / UKG
    'garage': 'Garage / UKG',
    'uk garage': 'Garage / UKG',
    'ukg': 'Garage / UKG',
    '2-step': 'Garage / UKG',
    '2 step': 'Garage / UKG',
    'speed garage': 'Garage / UKG',
    'grime': 'Garage / UKG',

    # Experimental / Noise / IDM
    'experimental': 'Experimental / Noise / IDM',
    'experimental electronic': 'Experimental / Noise / IDM',
    'noise': 'Experimental / Noise / IDM',
    'idm': 'Experimental / Noise / IDM',
    'ambient': 'Experimental / Noise / IDM',
    'drone': 'Experimental / Noise / IDM',
    'leftfield': 'Experimental / Noise / IDM',
    'avant-garde': 'Experimental / Noise / IDM',

    # Hyperpop / Glitch
    'hyperpop': 'Hyperpop / Glitch',
    'glitch': 'Hyperpop / Glitch',
    'glitch hop': 'Hyperpop / Glitch',
    'glitchcore': 'Hyperpop / Glitch',
    'digicore': 'Hyperpop / Glitch',
    'hexd': 'Hyperpop / Glitch',
    'hex d': 'Hyperpop / Glitch',
    'pc music': 'Hyperpop / Glitch',

    # EBM / Industrial
    'ebm': 'EBM / Industrial',
    'industrial': 'EBM / Industrial',
    'electro-industrial': 'EBM / Industrial',
    'darkwave': 'EBM / Industrial',
    'electronic body music': 'EBM / Industrial',

    # Live Electronic
    'live electronic': 'Live Electronic',
    'live techno': 'Live Electronic',
    'modular': 'Live Electronic',
    'live': 'Live Electronic',
}


def _split_genre_tokens(raw):
    if not raw:
        return []
    return [p.strip() for p in raw.replace('·', ',').split(',') if p.strip()]


def clean_genre_tokens(raw):
    """Return the sub-genre tokens from *raw* with noise descriptors removed."""
    return [t for t in _split_genre_tokens(raw) if t.lower() not in _GENRE_NOISE]


def parent_genres(raw):
    """Map a comma-separated genre string to a de-duplicated list of parents.

    Noise descriptors (concert, club, festival, …) are dropped. Unknown
    tokens collapse to ``'Other'``. The result is ordered by
    :data:`PARENT_GENRES_ORDER`.
    """
    seen = set()
    for token in _split_genre_tokens(raw):
        low = token.lower()
        if low in _GENRE_NOISE:
            continue
        seen.add(_GENRE_PARENT_MAP.get(low, 'Other'))
    return [p for p in PARENT_GENRES_ORDER if p in seen]


# ---------------------------------------------------------------------------
# Ticket URL cleanup
# ---------------------------------------------------------------------------

# Generic "buy tickets" landing pages per source. Matched after stripping
# query/fragment/trailing slash and lowercasing.
_GENERIC_TICKET_URLS = {
    'metalgigs': {'https://metalgigs.ch/tickets/kaufen'},
}


def clean_ticket_url(url, source):
    """Return None when *url* is a generic landing page for *source*.

    Returns None for empty input or a matched generic URL; otherwise
    returns the stripped original.
    """
    if not url:
        return None
    trimmed = url.strip()
    if not trimmed:
        return None
    normalised = trimmed.split('?', 1)[0].split('#', 1)[0].rstrip('/').lower()
    generics = _GENERIC_TICKET_URLS.get((source or '').lower(), set())
    if normalised in generics:
        return None
    return trimmed
