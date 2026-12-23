"""Read explicit Schema.org metadata without inventing product dates or store addresses."""
from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import replace
from datetime import date, timedelta
from urllib.parse import unquote, urljoin, urlsplit

from bs4 import BeautifulSoup

from ..domain.models import LocaleInfo, ProductItem, StoreLocation
from ..domain.services import haversine_distance_km
from .html_discovery import ARTICLE_CODE_PATTERN


def _objects(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _objects(child)
    elif isinstance(value, list):
        for child in value:
            yield from _objects(child)


def jsonld_objects(html):
    """Support standalone objects, arrays and @graph containers."""
    for script in BeautifulSoup(html, "html.parser").select('script[type="application/ld+json"]'):
        try:
            yield from _objects(json.loads(script.get_text()))
        except (ValueError, TypeError, RecursionError):
            continue


def _is_type(obj, *types):
    value = obj.get("@type", [])
    return any(t in types for t in ([value] if isinstance(value, str) else value or []))


def parse_dated_preview(locale: LocaleInfo, html: str, current_start: date) -> list[ProductItem]:
    """Accept only explicitly dated products in the three subsequent offer weeks."""
    result = {}
    for obj in jsonld_objects(html):
        if not _is_type(obj, "Product"):
            continue
        url = urljoin(locale.base_url, str(obj.get("url") or ""))
        path = urlsplit(url)
        if path.scheme != "https" or path.netloc != urlsplit(locale.base_url).netloc:
            continue
        match = re.fullmatch(
            rf"/{re.escape(locale.hreflang)}/p/({ARTICLE_CODE_PATTERN})/[^/]+/?", path.path
        )
        if not match or not obj.get("name"):
            continue
        offers = obj.get("offers", [])
        for offer in ([offers] if isinstance(offers, dict) else offers or []):
            if not isinstance(offer, dict):
                continue
            try:
                start = date.fromisoformat(offer["validFrom"][:10])
                end = date.fromisoformat((offer.get("validThrough") or offer["priceValidUntil"])[:10])
            except (KeyError, ValueError, TypeError):
                continue
            offset = (start - current_start).days
            if offset not in (7, 14, 21) or end != start + timedelta(days=6):
                continue
            scope = {7: "next_week", 14: "week_3", 21: "week_4"}[offset]
            try:
                price = float(offer["price"])
            except (KeyError, ValueError, TypeError):
                price = None
            item = ProductItem(str(obj["name"]), url, article_code=match[1],
                is_weekly_deal=True, deal_week_scope=scope, valid_from=start, valid_to=end,
                price=price, currency=offer.get("priceCurrency") or locale.currency)
            result[(match[1], start)] = item
    return list(result.values())


def enrich_store_from_jsonld(store: StoreLocation, url: str, html: str) -> StoreLocation:
    """Accept a store detail only when its published position matches the map marker."""
    for obj in jsonld_objects(html):
        if not _is_type(obj, "Store", "LocalBusiness", "DiscountStore"):
            continue
        geo, address = obj.get("geo"), obj.get("address")
        if not isinstance(geo, dict) or not isinstance(address, dict):
            continue
        try:
            distance = haversine_distance_km(store.latitude, store.longitude,
                float(geo["latitude"]), float(geo["longitude"]))
        except (KeyError, TypeError, ValueError):
            continue
        if not distance <= 0.075:
            continue
        hours = {}
        specs = obj.get("openingHoursSpecification") or []
        for spec in ([specs] if isinstance(specs, dict) else specs):
            if not isinstance(spec, dict):
                continue
            days = spec.get("dayOfWeek", [])
            for day in ([days] if isinstance(days, str) else days):
                if isinstance(day, str) and spec.get("opens") and spec.get("closes"):
                    hours[day.rsplit("/", 1)[-1]] = f"{spec['opens']}–{spec['closes']}"
        raw = obj.get("openingHours") or []
        for value in ([raw] if isinstance(raw, str) else raw):
            if isinstance(value, str):
                day, _, span = value.partition(" ")
                if day and span:
                    hours.setdefault(day, span)
        return replace(store, name=str(obj.get("name") or store.name),
            street=str(address.get("streetAddress") or store.street),
            postal_code=str(address.get("postalCode") or store.postal_code),
            city=str(address.get("addressLocality") or store.city),
            store_url=url, opening_hours=hours or store.opening_hours,
            details_source="Action.com" if address.get("streetAddress") and address.get("postalCode") and address.get("addressLocality") and hours else "Action.com / OpenStreetMap" if store.details_source == "OpenStreetMap" else "Action.com")
    return store


def _address_key(value):
    """Compare addresses without diacritics, punctuation or differences in case."""
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize(
        "NFKD", str(value).casefold().replace("ß", "ss")
    ).encode("ascii", "ignore").decode())


def enrich_store_from_official_link(store, url, html, *, website_confirmed=False):
    """Read German official route links when JSON-LD is unavailable.

    The route target is accepted only after a verified OSM shop links to this exact
    official page or its published street and postcode match the OSM shop address.
    Do not use an arbitrary nearest road or a generic map URL.
    """
    soup = BeautifulSoup(html, "html.parser")
    if "/de-" not in urlsplit(url).path:
        return store
    for link in soup.select("a[href]"):
        target = urlsplit(str(link.get("href", "")))
        if target.scheme != "https" or target.netloc not in ("maps.google.com", "www.google.com"):
            continue
        prefix = "/maps/search/"
        if not target.path.startswith(prefix):
            continue
        parts = [part.strip() for part in unquote(target.path[len(prefix):]).split(",")]
        if len(parts) != 4 or parts[0].casefold() != "action" or parts[3] not in ("DE", "AT", "CH"):
            continue
        match = re.fullmatch(r"(\d{4,5})\s+(.+)", parts[2])
        if not match:
            continue
        street, postal_code, city = parts[1], match[1], match[2]
        if not street or (store.country_code and store.country_code != parts[3]):
            continue
        address_confirmed = (bool(store.street and store.postal_code)
            and _address_key(store.street) == _address_key(street)
            and store.postal_code == postal_code)
        if not (website_confirmed or address_confirmed):
            continue
        hours = {}
        days = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
        pattern = re.compile(r"^(?:\d{1,2}:\d{2}\s*[-–]\s*\d{1,2}:\d{2}|Geschlossen)$", re.I)
        texts = list(soup.stripped_strings)
        for index, value in enumerate(texts[:-1]):
            if value in days and pattern.fullmatch(texts[index + 1]):
                hours.setdefault(value, texts[index + 1])
        # Keep existing OSM hours unless all seven days were parsed from the official page.
        heading = soup.find("h1")
        return replace(store, name=heading.get_text(" ", strip=True) if heading else store.name,
            street=street, postal_code=postal_code, city=city, store_url=url,
            opening_hours=hours if len(hours) == 7 else store.opening_hours,
            details_source="Action.com" if len(hours) == 7 or store.details_source != "OpenStreetMap"
                           else "Action.com / OpenStreetMap")
    return store
