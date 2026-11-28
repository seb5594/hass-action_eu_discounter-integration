"""Store locator gateway built on Action's embedded store coordinate dataset."""

from __future__ import annotations

import logging

from ..domain.interfaces import ActionStoreLocatorGateway
from ..domain.models import LocaleInfo, StoreLocation
from .html_discovery import discover_storefront_endpoints, parse_store_coordinates
from .http_client import ActionHttpClient
from .locale_registry import country_for_coordinates

_LOGGER = logging.getLogger(__name__)

# The store-locator page ``/{hreflang}/laden/`` embeds the entire European store network
# (several thousand stores) as a flight-payload coordinate array. That single request is
# enough to plot the nearest stores on the Home Assistant map, so no dedicated store API
# is required. Detail enrichment (official name, street, opening hours) lives on each
# store's own detail page and is kept as a documented extension below.
USE_STORE_LOCATOR_API = False


class ActionWebStoreGateway(ActionStoreLocatorGateway):
    """Retrieves Action store locations for a locale from the embedded coordinate set."""

    def __init__(self, http_client: ActionHttpClient) -> None:
        self._http = http_client
        self._stores_url_cache: dict[str, str] = {}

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
        _LOGGER.debug("Parsed %d active Action stores for %s", len(stores), locale.hreflang)
        return stores

    async def _resolve_stores_url(self, locale: LocaleInfo) -> str:
        """Discover the locale's store-locator URL from its homepage, caching the result."""
        if locale.hreflang not in self._stores_url_cache:
            home_html = await self._http.get_text(locale.base_url)
            endpoints = discover_storefront_endpoints(locale, home_html)
            # Fall back to the common ``/laden/``-style path only if discovery fails; the
            # discovered URL is always preferred because the slug is localized per market.
            self._stores_url_cache[locale.hreflang] = endpoints.stores_url or (
                f"{locale.base_url}laden/"
            )
        return self._stores_url_cache[locale.hreflang]

    async def _fetch_stores_via_api_branch(
        self,
        locale: LocaleInfo,
        latitude: float,
        longitude: float,
    ) -> list[StoreLocation]:
        """Extension point for detail-enriched store results.

        TODO(next-entity): Action's numeric store id (from the coordinate dataset) has no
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
