"""Store locator gateway with JSON/API branch and directory fallback."""

from __future__ import annotations

import logging

from ..domain.interfaces import ActionStoreLocatorGateway
from ..domain.models import LocaleInfo, StoreLocation
from .html_discovery import discover_storefront_endpoints, extract_next_data
from .http_client import ActionHttpClient

_LOGGER = logging.getLogger(__name__)

# Toggle once the store locator JSON/GraphQL endpoint from dump '3. Fillialen in der Nähe' is wired.
USE_STORE_LOCATOR_API = False


class ActionWebStoreGateway(ActionStoreLocatorGateway):
    """Retrieves nearby Action stores for a locale."""

    def __init__(self, http_client: ActionHttpClient) -> None:
        self._http = http_client

    async def fetch_stores_near(
        self,
        locale: LocaleInfo,
        latitude: float,
        longitude: float,
        radius_km: float,
        limit: int,
    ) -> list[StoreLocation]:
        if USE_STORE_LOCATOR_API:
            return await self._fetch_stores_via_api_branch(
                locale=locale,
                latitude=latitude,
                longitude=longitude,
                radius_km=radius_km,
                limit=limit,
            )

        return await self._fetch_stores_via_html_branch(locale)

    async def _fetch_stores_via_api_branch(
        self,
        locale: LocaleInfo,
        latitude: float,
        longitude: float,
        radius_km: float,
        limit: int,
    ) -> list[StoreLocation]:
        """Branch stub for Action's store locator JSON/GraphQL endpoint.

        TODO(next-entity):
        1. Inspect '3. Fillialen in der Nähe ...htm' and '3. Fillialen in der Nähe ..._files/'
           (which includes Google Maps & Places scripts) to extract the exact store search
           GraphQL query or REST JSON endpoint accepting lat/lng and returning store_id,
           address, lat/lng coordinates, and 7-day opening hours.
        2. Note: Stores near borders can cross into neighboring countries; preserve each
           store's own country_code. Action does NOT publish per-store stock levels.
        """
        _LOGGER.debug(
            "Store locator API branch not yet implemented (lat=%s, lon=%s, radius=%s, limit=%s)",
            latitude,
            longitude,
            radius_km,
            limit,
        )
        return []

    async def _fetch_stores_via_html_branch(self, locale: LocaleInfo) -> list[StoreLocation]:
        """Fallback branch reading the locale's A-Z store directory page.

        TODO(next-entity):
        The '/{hreflang}/laden/' page lists cities alphabetically linking to
        '/{hreflang}/laden/l/{city-region}/'. Parse __NEXT_DATA__ or city detail pages
        to extract coordinates and opening hours when the direct store API is unavailable.
        """
        home_html = await self._http.get_text(locale.base_url)
        endpoints = discover_storefront_endpoints(locale, home_html)
        if not endpoints.stores_url:
            return []

        dir_html = await self._http.get_text(endpoints.stores_url)
        next_data = extract_next_data(dir_html)
        if next_data:
            _LOGGER.debug(
                "Store directory __NEXT_DATA__ found for %s; awaiting schema mapping.",
                locale.hreflang,
            )
        return []
