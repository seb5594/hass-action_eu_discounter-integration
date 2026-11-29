"""Read explicit Schema.org metadata without inventing product dates or store addresses."""
from __future__ import annotations

import json
import re
from dataclasses import replace
from datetime import date, timedelta
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from ..domain.models import LocaleInfo, ProductItem, StoreLocation
from ..domain.services import haversine_distance_km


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
        match = re.fullmatch(rf"/{re.escape(locale.hreflang)}/p/(\d{{7}})/[^/]+/?", path.path)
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
            details_source="Action" if address.get("streetAddress") and address.get("postalCode") and address.get("addressLocality") and hours else "Action / OpenStreetMap" if store.details_source == "OpenStreetMap" else "Action")
    return store
