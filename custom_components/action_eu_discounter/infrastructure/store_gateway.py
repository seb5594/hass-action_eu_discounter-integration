"""Store locator gateway built on Action.com's embedded store coordinate dataset."""

from __future__ import annotations

import logging

from ..domain.interfaces import ActionStoreLocatorGateway
from ..domain.models import LocaleInfo, StoreLocation
from .html_discovery import parse_store_coordinates
from .http_client import ActionHttpClient, ActionHttpError
from .locale_registry import country_for_coordinates
from .sitemap_discovery import SitemapDiscovery, locale_path
from .structured_details import enrich_store_from_jsonld, enrich_store_from_official_link
from .store_lookup import apply_osm_tags, sitemap_candidates
from ..domain.services import sort_stores_by_distance
from time import monotonic

_LOGGER = logging.getLogger(__name__)

# The store-locator page ``/{hreflang}/laden/`` embeds the entire European store network
# (several thousand stores) as a flight-payload coordinate array. That single request is
# enough to plot the nearest stores on the Home Assistant map, so no dedicated store API
# is required. Detail enrichment (official name, street, opening hours) lives on each
# store's own detail page and is kept as a documented extension below.
USE_STORE_LOCATOR_API = False


class ActionWebStoreGateway(ActionStoreLocatorGateway):
    """Retrieves Action.com store locations for a locale from the embedded coordinate set."""

    def __init__(self, http_client: ActionHttpClient, discovery: SitemapDiscovery | None = None,
                 coordinate_lookup=None, app_gateway=None) -> None:
        self._http = http_client
        self._discovery = discovery or SitemapDiscovery(http_client)
        self._details_cache = {}
        self._coordinate_lookup = coordinate_lookup
        self._app = app_gateway
        self._app_details_cache = {}
        self._app_retry_at = 0.0

    async def fetch_stores_near(
        self,
        locale: LocaleInfo,
        latitude: float,
        longitude: float,
        radius_km: float,
        limit: int,
    ) -> list[StoreLocation]:
        """Return all active stores as coordinate markers.

        Distance filtering, sorting and the ``limit`` are applied by the domain layer
        (``sort_stores_by_distance``) so this gateway stays free of geo math.
        """
        if USE_STORE_LOCATOR_API:
            return await self._fetch_stores_via_api_branch(locale, latitude, longitude)

        stores_url = await self._resolve_stores_url(locale)
        html = await self._http.get_text(stores_url)
        coordinates = parse_store_coordinates(html)

        stores: list[StoreLocation] = []
        for raw in coordinates:
            if raw.permanently_closed:
                continue
            country = country_for_coordinates(raw.latitude, raw.longitude) or locale.country_code
            stores.append(
                StoreLocation(
                    store_id=raw.store_id,
                    # Name/address/opening hours are not part of the coordinate dataset;
                    # they can be enriched from the store detail page (see branch below).
                    name=f"Store {raw.store_id}",
                    street="",
                    postal_code="",
                    city="",
                    country_code=country,
                    latitude=raw.latitude,
                    longitude=raw.longitude,
                    store_url=stores_url,
                )
            )
        _LOGGER.debug("Parsed %d active Action.com stores for %s", len(stores), locale.hreflang)
        nearby = sort_stores_by_distance(stores, home_lat=latitude, home_lon=longitude, radius_km=radius_km, limit=limit)
        # Prefer the APK-derived, live-verified official numeric-ID API.
        if self._app:
            enriched = []
            for store in nearby:
                key = (locale.hreflang, store.store_id)
                cached = self._app_details_cache.get(key)
                if cached and cached[0] > monotonic():
                    enriched.append(cached[1])
                    continue
                if monotonic() < self._app_retry_at:
                    enriched.append(store)
                    continue
                try:
                    detail = await self._app.store_details(locale, store)
                except ActionHttpError as err:
                    if err.retry_after:
                        self._app_retry_at = monotonic() + err.retry_after
                    else:
                        self._app_details_cache[key] = (monotonic() + 3600, store)
                    enriched.append(store)
                    continue
                self._app_details_cache[key] = (monotonic() + 12 * 3600, detail)
                enriched.append(detail)
            nearby = enriched
        # First try store-specific URLs supplied by the locator; never scan hundreds of pages.
        from .html_discovery import extract_flight_payload, extract_json_array
        from urllib.parse import urljoin
        raw_items = extract_json_array(extract_flight_payload(html), "stores") or []
        references = {}
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            ref = item.get("url") or item.get("storeUrl") or item.get("slug")
            if not isinstance(ref, str) or not ref:
                continue
            candidate = urljoin(stores_url, ref)
            path = locale_path(locale, candidate)
            parent = locale_path(locale, stores_url)
            if path and parent and path[:len(parent)] == parent and len(path) > len(parent):
                references[str(item.get("id"))] = candidate
        result = []
        for store in nearby:
            if all((store.street, store.postal_code, store.city, store.opening_hours)):
                result.append(store)
                continue
            url = references.get(store.store_id)
            if not url:
                result.append(store)
                continue
            cache_key = (locale.hreflang, store.store_id, url)
            cached = self._details_cache.get(cache_key)
            if cached and cached[0] > monotonic():
                result.append(cached[1])
                continue
            try:
                detail = enrich_store_from_jsonld(store, url, await self._http.get_text(url))
            except ActionHttpError as err:
                result.append(store)
                if err.retry_after is not None:
                    result.extend(nearby[len(result):])
                    break
                continue
            self._details_cache[cache_key] = (monotonic() + (24 * 3600 if detail.street else 3600), detail)
            result.append(detail)
        if self._coordinate_lookup:
            incomplete = [store for store in result
                          if not all((store.street, store.postal_code, store.city, store.opening_hours))]
            if incomplete:
                matched = await self._coordinate_lookup.lookup(incomplete)
                endpoints = await self._discovery.get_endpoints(locale)
                enriched = []
                rate_limited = False
                for store in result:
                    tags = matched.get(store.store_id)
                    if not tags:
                        enriched.append(store)
                        continue
                    store = apply_osm_tags(store, tags)
                    # A sitemap URL is a candidate, not a verified identity; validate coordinates.
                    for url in (() if rate_limited else sitemap_candidates(store, tags, endpoints.store_detail_urls)):
                        cache_key = (locale.hreflang, store.store_id, url)
                        cached = self._details_cache.get(cache_key)
                        if cached and cached[0] > monotonic():
                            detail = cached[1]
                        else:
                            try:
                                page = await self._http.get_text(url)
                                detail = enrich_store_from_jsonld(store, url, page)
                                if detail.store_url != url:
                                    websites = {str(tags.get(key, "")).rstrip("/")
                                                for key in ("website", "contact:website")}
                                    detail = enrich_store_from_official_link(store, url, page,
                                        website_confirmed=url.rstrip("/") in websites)
                            except ActionHttpError as err:
                                rate_limited = err.retry_after is not None
                                break
                            self._details_cache[cache_key] = (monotonic() + 24 * 3600, detail)
                        if detail.store_url == url:
                            store = detail
                            break
                    enriched.append(store)
                result = enriched
        return result

    async def _resolve_stores_url(self, locale: LocaleInfo) -> str:
        """Resolve the store locator from the shared sitemap-first discovery cache."""
        endpoints = await self._discovery.get_endpoints(locale)
        # Fall back to the common ``/laden/``-style path only if discovery fails; the
        # discovered URL is always preferred because the slug is localized per market.
        return endpoints.stores_url or f"{locale.base_url}laden/"

    async def _fetch_stores_via_api_branch(
        self,
        locale: LocaleInfo,
        latitude: float,
        longitude: float,
    ) -> list[StoreLocation]:
        """Extension point for detail-enriched store results.

        TODO(next-entity): Action.com's numeric store id (from the coordinate dataset) has no
        public URL mapping, so opening hours and the official store name require resolving
        each store's detail page (``/{hreflang}/laden/{store-slug}/``), whose JSON-LD
        ``Store`` object carries ``name``, ``address``, ``geo`` and a 7-day
        ``openingHours`` specification. A practical approach: cross-reference the nearest
        coordinates against the store detail pages listed in ``store-sitemap.xml``, then
        populate ``street``, ``postal_code``, ``city`` and ``opening_hours``.
        """
        _LOGGER.debug(
            "Store detail-enrichment branch not implemented (lat=%s, lon=%s)",
            latitude,
            longitude,
        )
        return []
