"""Catalog, weekly deals, moments, and product recall gateways (public, no account)."""

from __future__ import annotations

import logging

from ..domain.interfaces import ActionCatalogGateway, ActionRecallGateway
from ..domain.models import (
    CategoryNode,
    LocaleInfo,
    MomentCollection,
    ProductItem,
    ProductRecall,
)
from .html_discovery import (
    StorefrontEndpoints,
    discover_storefront_endpoints,
    parse_product_cards,
    parse_recall_cards,
)
from .http_client import ActionHttpClient

_LOGGER = logging.getLogger(__name__)

# Action also exposes an Algolia-backed search backend (observed index naming
# ``Production_products_{hreflang}``). Direct index access would require the public
# Search-Only API key extracted from the JS bundle. The SSR HTML parsed below is more
# robust (no rotating key, no ToS-sensitive API usage), so the API branch stays off by
# default and is kept only as a documented extension point for the next developer.
USE_GRAPHQL_OR_ALGOLIA_API = False


class ActionWebCatalogGateway(ActionCatalogGateway, ActionRecallGateway):
    """Fetches Action catalog, deals, moments and recalls from the SSR storefront."""

    def __init__(self, http_client: ActionHttpClient) -> None:
        self._http = http_client
        self._endpoints_cache: dict[str, StorefrontEndpoints] = {}

    async def _ensure_endpoints(self, locale: LocaleInfo) -> StorefrontEndpoints:
        """Discover and cache the locale's landing URLs from its homepage once."""
        if locale.hreflang not in self._endpoints_cache:
            html = await self._http.get_text(locale.base_url)
            self._endpoints_cache[locale.hreflang] = discover_storefront_endpoints(locale, html)
        return self._endpoints_cache[locale.hreflang]

    async def fetch_categories(self, locale: LocaleInfo) -> list[CategoryNode]:
        endpoints = await self._ensure_endpoints(locale)
        return endpoints.categories

    async def fetch_moments(self, locale: LocaleInfo) -> list[MomentCollection]:
        endpoints = await self._ensure_endpoints(locale)
        return endpoints.moments

    async def fetch_new_arrivals(self, locale: LocaleInfo) -> list[ProductItem]:
        if USE_GRAPHQL_OR_ALGOLIA_API:
            return await self._fetch_products_via_search_api_branch(locale, facet="new")

        endpoints = await self._ensure_endpoints(locale)
        if not endpoints.new_arrivals_url:
            _LOGGER.debug("No new-arrivals URL discovered for %s", locale.hreflang)
            return []

        html = await self._http.get_text(endpoints.new_arrivals_url)
        return parse_product_cards(locale, html, is_new=True)

    async def fetch_weekly_deals(
        self,
        locale: LocaleInfo,
        include_next_week: bool = False,
    ) -> list[ProductItem]:
        items: list[ProductItem] = []

        if USE_GRAPHQL_OR_ALGOLIA_API:
            items.extend(await self._fetch_products_via_search_api_branch(locale, facet="deals"))
        else:
            endpoints = await self._ensure_endpoints(locale)
            if endpoints.weekly_deals_url:
                html = await self._http.get_text(endpoints.weekly_deals_url)
                items.extend(
                    parse_product_cards(
                        locale,
                        html,
                        is_weekly_deal=True,
                        deal_week_scope="current_week",
                    )
                )

        if include_next_week:
            items.extend(await self._fetch_next_week_deals_app_branch(locale))

        return items

    async def fetch_recalls(self, locale: LocaleInfo) -> list[ProductRecall]:
        endpoints = await self._ensure_endpoints(locale)
        if not endpoints.recalls_url:
            _LOGGER.debug("No recalls URL discovered for %s", locale.hreflang)
            return []

        html = await self._http.get_text(endpoints.recalls_url)
        return parse_recall_cards(locale, html)

    async def _fetch_products_via_search_api_branch(
        self,
        locale: LocaleInfo,
        facet: str,
    ) -> list[ProductItem]:
        """Extension point for Action's Algolia search backend.

        TODO(next-entity): Extract the Algolia Application ID and public Search-Only API
        key from the JS bundle, then query index ``Production_products_{hreflang}`` with
        the relevant facet (e.g. ``new``) and map hits to :class:`ProductItem`. Enable by
        flipping ``USE_GRAPHQL_OR_ALGOLIA_API`` to ``True``. SSR parsing remains the
        fallback whenever the key rotates or the request is throttled.
        """
        _LOGGER.debug("Search-API branch not populated for %s (facet=%s)", locale.hreflang, facet)
        return []

    async def _fetch_next_week_deals_app_branch(self, locale: LocaleInfo) -> list[ProductItem]:
        """Extension point for next week's deals (exposed only in the Action mobile app).

        The public website shows the current week and redirects users to the app
        (``com.action.consumerapp``) for upcoming offers, so there is no SSR source for
        next week online.

        TODO(next-entity): If the mobile app's upcoming-deals endpoint is discovered,
        query it here and set ``ProductItem.deal_week_scope = "next_week"``.
        """
        _LOGGER.debug(
            "Next-week deals requested for %s, but the mobile-app branch is not configured.",
            locale.hreflang,
        )
        return []
