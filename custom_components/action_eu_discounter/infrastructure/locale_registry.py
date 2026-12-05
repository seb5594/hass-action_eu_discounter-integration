"""Verified registry of all 20 European Action.com hrefLang storefronts and geo-detection."""

from __future__ import annotations

from ..domain.models import LocaleInfo

ACTION_BASE_ROOT = "https://www.action.com"

# Complete list of verified European markets from https://www.action.com/.
# Columns: hrefLang, ISO country, language, English country label, currency.
# Verified EUR markets carry their currency; non-Euro markets leave it as None until a
# price is parsed from the regional storefront (prices are not published on the web
# catalog, so this currently stays informational only).
_MARKETS: tuple[tuple[str, str, str, str, str | None], ...] = (
    ("cs-cz", "CZ", "cs", "Czech Republic", None),
    ("de-at", "AT", "de", "Austria", "EUR"),
    ("de-ch", "CH", "de", "Switzerland (DE)", None),
    ("de-de", "DE", "de", "Germany", "EUR"),
    ("es-es", "ES", "es", "Spain", "EUR"),
    ("fr-be", "BE", "fr", "Belgium (FR)", "EUR"),
    ("fr-ch", "CH", "fr", "Switzerland (FR)", None),
    ("fr-fr", "FR", "fr", "France", "EUR"),
    ("fr-lu", "LU", "fr", "Luxembourg", "EUR"),
    ("it-ch", "CH", "it", "Switzerland (IT)", None),
    ("it-it", "IT", "it", "Italy", "EUR"),
    ("nl-be", "BE", "nl", "Belgium (NL)", "EUR"),
    ("nl-nl", "NL", "nl", "Netherlands", "EUR"),
    ("pl-pl", "PL", "pl", "Poland", None),
    ("pt-pt", "PT", "pt", "Portugal", "EUR"),
    ("ro-ro", "RO", "ro", "Romania", None),
    ("sk-sk", "SK", "sk", "Slovakia", "EUR"),
    ("hr-hr", "HR", "hr", "Croatia", "EUR"),
    ("sl-si", "SI", "sl", "Slovenia", "EUR"),
    ("bg-bg", "BG", "bg", "Bulgaria", None),
)

LOCALE_REGISTRY: dict[str, LocaleInfo] = {
    hreflang: LocaleInfo(
        hreflang=hreflang,
        country_code=country_code,
        language_code=language_code,
        country_name=country_name,
        base_url=f"{ACTION_BASE_ROOT}/{hreflang}/",
        currency=currency,
    )
    for hreflang, country_code, language_code, country_name, currency in _MARKETS
}

# Approximate bounding boxes (min_lat, max_lat, min_lon, max_lon) for Home zone inference
_COUNTRY_BOUNDS: tuple[tuple[str, float, float, float, float], ...] = (
    ("NL", 50.75, 53.56, 3.36, 7.23),
    ("BE", 49.49, 51.51, 2.54, 6.41),
    ("LU", 49.44, 50.19, 5.73, 6.53),
    ("DE", 47.27, 55.06, 5.87, 15.04),
    ("AT", 46.37, 49.02, 9.53, 17.16),
    ("CH", 45.82, 47.81, 5.96, 10.49),
    ("FR", 41.33, 51.09, -5.14, 9.56),
    ("ES", 36.00, 43.79, -9.30, 3.33),
    ("PT", 36.96, 42.15, -9.50, -6.19),
    ("IT", 35.49, 47.09, 6.63, 18.52),
    ("PL", 49.00, 54.84, 14.12, 24.15),
    ("CZ", 48.55, 51.06, 12.09, 18.86),
    ("SK", 47.73, 49.61, 16.83, 22.57),
    ("SI", 45.42, 46.88, 13.38, 16.61),
    ("HR", 42.39, 46.55, 13.49, 19.45),
    ("RO", 43.62, 48.27, 20.26, 29.71),
    ("BG", 41.24, 44.22, 22.36, 28.61),
)

_DEFAULT_HREFLANG_BY_COUNTRY: dict[str, str] = {
    "CZ": "cs-cz",
    "AT": "de-at",
    "CH": "de-ch",
    "DE": "de-de",
    "ES": "es-es",
    "BE": "nl-be",
    "FR": "fr-fr",
    "LU": "fr-lu",
    "IT": "it-it",
    "NL": "nl-nl",
    "PL": "pl-pl",
    "PT": "pt-pt",
    "RO": "ro-ro",
    "SK": "sk-sk",
    "HR": "hr-hr",
    "SI": "sl-si",
    "BG": "bg-bg",
}

_COUNTRY_BY_TIMEZONE: dict[str, str] = {
    "Europe/Berlin": "DE",
    "Europe/Busingen": "DE",
    "Europe/Vienna": "AT",
    "Europe/Zurich": "CH",
    "Europe/Amsterdam": "NL",
    "Europe/Brussels": "BE",
    "Europe/Luxembourg": "LU",
    "Europe/Paris": "FR",
    "Europe/Madrid": "ES",
    "Europe/Lisbon": "PT",
    "Europe/Rome": "IT",
    "Europe/Warsaw": "PL",
    "Europe/Prague": "CZ",
    "Europe/Bratislava": "SK",
    "Europe/Ljubljana": "SI",
    "Europe/Zagreb": "HR",
    "Europe/Bucharest": "RO",
    "Europe/Sofia": "BG",
}


def get_locale(hreflang: str) -> LocaleInfo:
    """Return LocaleInfo for a given hrefLang key, falling back to de-de."""
    return LOCALE_REGISTRY.get(hreflang.lower(), LOCALE_REGISTRY["de-de"])


def country_for_coordinates(latitude: float, longitude: float) -> str | None:
    """Reverse-map WGS84 coordinates to an ISO country code via market bounding boxes.

    Used to label individual stores (which may sit across a border) without any extra
    network request. Returns None when the point is outside all known Action.com markets.
    """
    for code, min_lat, max_lat, min_lon, max_lon in _COUNTRY_BOUNDS:
        if min_lat <= latitude <= max_lat and min_lon <= longitude <= max_lon:
            return code
    return None


def resolve_hreflang_from_context(
    home_lat: float | None,
    home_lon: float | None,
    core_country: str | None,
    core_language: str | None,
    time_zone: str | None = None,
) -> str:
    """Resolve the best matching hrefLang tag from zone.home, core config, and time zone."""
    lang = (core_language or "").split("-")[0].lower()

    # 1. Primary heuristic: Home Assistant zone.home coordinates
    if home_lat is not None and home_lon is not None:
        matched_countries = [
            code
            for code, min_lat, max_lat, min_lon, max_lon in _COUNTRY_BOUNDS
            if min_lat <= home_lat <= max_lat and min_lon <= home_lon <= max_lon
        ]
        if core_country and core_country.upper() in matched_countries:
            return _match_country_and_language(core_country.upper(), lang)
        if matched_countries:
            return _match_country_and_language(matched_countries[0], lang)

    # 2. Secondary heuristic: Home Assistant Core country + language
    if core_country:
        country_upper = core_country.upper()
        if country_upper in _DEFAULT_HREFLANG_BY_COUNTRY:
            return _match_country_and_language(country_upper, lang)

    # 3. Tertiary heuristic: Home Assistant Core time zone
    if time_zone and time_zone in _COUNTRY_BY_TIMEZONE:
        return _match_country_and_language(_COUNTRY_BY_TIMEZONE[time_zone], lang)

    # 4. Fallback default
    return "de-de"


def _match_country_and_language(country_code: str, language_code: str) -> str:
    """Pick multi-lingual country variants (CH, BE) when language matches."""
    if language_code:
        candidate = f"{language_code}-{country_code.lower()}"
        if candidate in LOCALE_REGISTRY:
            return candidate
    return _DEFAULT_HREFLANG_BY_COUNTRY.get(country_code, "de-de")
