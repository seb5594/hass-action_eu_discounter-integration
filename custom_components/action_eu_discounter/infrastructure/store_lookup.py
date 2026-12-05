"""Coordinate-based store enrichment using an optional, bounded OpenStreetMap query.

Only public Action.com store coordinates are sent. No Home Assistant home coordinates or
Action.com authentication cookies are included. OSM data is a fallback, not proof of a
store absent from the official map.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from dataclasses import replace
from time import time
from urllib.parse import urlencode, urlsplit

from ..domain.models import StoreLocation
from ..domain.services import haversine_distance_km
from .http_client import ActionHttpError

OSM_ENDPOINT = "https://overpass-api.de/api/interpreter"
CACHE_TTL = 7 * 86400
RETRY_TTL = 24 * 3600
MAX_LOOKUPS = 20


def _text(value):
    return str(value or "").strip()


def _normalize(value):
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize(
        "NFKD", _text(value).casefold().replace("ß", "ss")
    ).encode("ascii", "ignore").decode()).strip("-")


def build_store_query(stores):
    """Build one small Overpass query for already-known public store positions."""
    clauses = []
    for store in stores[:MAX_LOOKUPS]:
        if not (math.isfinite(store.latitude) and math.isfinite(store.longitude)
                and -90 <= store.latitude <= 90 and -180 <= store.longitude <= 180):
            continue
        around = f"(around:180,{store.latitude:.6f},{store.longitude:.6f})"
        for tag in ("brand", "name"):
            clauses.append(f'nwr{around}["shop"]["{tag}"~"^Action$",i];')
    if not clauses:
        return None
    return "[out:json][timeout:15];(" + "".join(clauses) + ");out center;"


def _position(element):
    raw = element.get("center", element)
    try:
        lat, lon = float(raw["lat"]), float(raw["lon"])
    except (KeyError, ValueError, TypeError):
        return None
    return (lat, lon) if math.isfinite(lat) and math.isfinite(lon) else None


def match_osm_store(store, elements):
    """Match a uniquely nearby Action.com shop, never an arbitrary nearest building."""
    matches = []
    for element in elements:
        if not isinstance(element, dict):
            continue
        tags = element.get("tags", {})
        if not isinstance(tags, dict) or not tags.get("shop"):
            continue
        if not any(_text(tags.get(key)).casefold() == "action" for key in ("brand", "name")):
            continue
        if any(tags.get(key) for key in ("disused", "abandoned", "was:shop", "disused:shop")):
            continue
        position = _position(element)
        if position is None:
            continue
        distance = haversine_distance_km(store.latitude, store.longitude, *position)
        explicit_id = _text(tags.get("ref")) == store.store_id
        if distance <= (0.18 if explicit_id else 0.12):
            matches.append((not explicit_id, distance, tags))
    matches.sort(key=lambda item: item[:2])
    if not matches:
        return None
    if len(matches) > 1 and matches[0][0] == matches[1][0]:
        # Duplicate node/area with identical address is acceptable, two distinct shops are not.
        a, b = matches[0][2], matches[1][2]
        address_keys = ("addr:street", "addr:housenumber", "addr:postcode")
        if not all(a.get(key) and a.get(key) == b.get(key) for key in address_keys):
            return None
    return matches[0][2]


def apply_osm_tags(store, tags):
    """Use explicit shop address tags and preserve all official details."""
    street = " ".join(filter(None, (_text(tags.get("addr:street")),
                                    _text(tags.get("addr:housenumber")))))
    city = _text(tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village"))
    hours = _text(tags.get("opening_hours"))
    return replace(store,
        name=store.name if not store.name.startswith("Store ") else
             (f"Action.com {city}" if city else store.name),
        street=store.street or street,
        postal_code=store.postal_code or _text(tags.get("addr:postcode")),
        city=store.city or city,
        opening_hours=store.opening_hours or ({"osm": hours} if hours else {}),
        details_source=store.details_source or "OpenStreetMap",
    )


def sitemap_candidates(store, tags, urls):
    """Prefer an exact published website, otherwise shortlist by city and street."""
    indexed = set(urls)
    for key in ("website", "contact:website"):
        raw = _text(tags.get(key))
        if raw in indexed:
            return [raw]
        if raw and raw.rstrip("/") + "/" in indexed:
            return [raw.rstrip("/") + "/"]
    city = _normalize(store.city or tags.get("addr:city"))
    street = _normalize(tags.get("addr:street") or store.street)
    if not city or not street:
        return []
    ranked = []
    for url in urls:
        slug = _normalize(urlsplit(url).path.rsplit("/", 2)[-2])
        if city in slug and street in slug:
            ranked.append(url)
    return sorted(ranked)[:3]


class StoreCoordinateLookup:
    """Cache small OSM lookups for a week, including across Home Assistant restarts."""

    def __init__(self, public_http, storage=None, endpoint=OSM_ENDPOINT):
        self._http = public_http
        self._storage = storage
        self._endpoint = endpoint
        self._cache = None

    async def lookup(self, stores):
        if self._cache is None:
            self._cache = await self._storage.async_load() or {} if self._storage else {}
        now = time()
        keys = {store.store_id: f"{store.store_id}:{store.latitude:.5f}:{store.longitude:.5f}"
                for store in stores}
        pending = [store for store in stores if
                   self._cache.get(keys[store.store_id], {}).get("expires", 0) <= now]
        pending = pending[:MAX_LOOKUPS]
        query = build_store_query(pending)
        if query:
            try:
                url = self._endpoint + "?" + urlencode({"data": query})
                payload = json.loads(await self._http.get_text(url, headers={
                    "User-Agent": "HomeAssistant-ActionDiscounter/1.0 (+https://github.com/seb5594/hass-action_eu_discounter-integration)",
                    "Accept": "application/json",
                }))
                elements = payload.get("elements", []) if isinstance(payload, dict) else []
                if not isinstance(elements, list):
                    elements = []
                for store in pending:
                    tags = match_osm_store(store, elements)
                    self._cache[keys[store.store_id]] = {
                        "expires": now + (CACHE_TTL if tags else RETRY_TTL), "tags": tags,
                    }
            except (ActionHttpError, ValueError, TypeError):
                # Back off even after failure instead of retrying on every refresh.
                for store in pending:
                    self._cache[keys[store.store_id]] = {"expires": now + RETRY_TTL, "tags": None}
            self._cache = {key: val for key, val in self._cache.items()
                           if val.get("expires", 0) > now}
            if self._storage:
                await self._storage.async_save(self._cache)
        return {store.store_id: self._cache.get(keys[store.store_id], {}).get("tags")
                for store in stores}
