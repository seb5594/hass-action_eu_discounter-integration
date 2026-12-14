"""Catalog, weekly deals, moments, and product recall gateways (public, no account)."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from time import monotonic

from homeassistant.util import dt as dt_util

from ..domain.interfaces import ActionCatalogGateway, ActionRecallGateway
from ..domain.models import (
    CategoryNode,
    LocaleInfo,
    MomentCollection,
    ProductItem,
    ProductRecall,
)
from ..domain.services import compute_weekly_deal_window
from .html_discovery import (
    StorefrontEndpoints,
    # Homepage discovery is now handled centrally by SitemapDiscovery.
    parse_product_cards,
    parse_product_image,
    parse_recall_cards,
)
from .http_client import ActionHttpClient, ActionHttpError
from .leaflet_gateway import LeafletGateway
from .sitemap_discovery import SitemapDiscovery
from .structured_details import parse_dated_preview

_LOGGER = logging.getLogger(__name__)

# Action.com also exposes an Algolia-backed search backend (observed index naming
# ``Production_products_{hreflang}``). Direct index access would require the public
# Search-Only API key extracted from the JS bundle. The SSR HTML parsed below is more
# robust (no rotating key, no ToS-sensitive API usage), so the API branch stays off by
# default and is kept only as a documented extension point for the next developer.
USE_GRAPHQL_OR_ALGOLIA_API = False


class ActionWebCatalogGateway(ActionCatalogGateway, ActionRecallGateway):
    """Fetches Action.com catalog, deals, moments and recalls from the SSR storefront."""

    def __init__(self, http_client: ActionHttpClient, discovery: SitemapDiscovery | None = None,
                 app_gateway=None) -> None:
        self._http = http_client
        self._discovery = discovery or SitemapDiscovery(http_client)
        self._category_members = {}
        self._app = app_gateway
        self.offer_periods = {}
        self._leaflets = LeafletGateway(http_client)
        self.offer_sources = {}

    async def _ensure_endpoints(self, locale: LocaleInfo) -> StorefrontEndpoints:
        """Prefer cached sitemap URLs; use homepage discovery only as a fallback."""
        return await self._discovery.get_endpoints(locale)

    async def fetch_categories(self, locale: LocaleInfo) -> list[CategoryNode]:
        endpoints = await self._ensure_endpoints(locale)
        return endpoints.categories

    async def enrich_categories(self, locale, products, selected):
        """Match only article codes actually listed in selected, sitemap-discovered categories."""
        if not selected or not products:
            return products
        endpoints = await self._ensure_endpoints(locale)
        membership = {}
        for category in endpoints.categories:
            if not ({category.slug.casefold(), category.name.casefold()} & selected):
                continue
            key = (locale.hreflang, category.slug)
            cached = self._category_members.get(key)
            if cached and cached[0] > monotonic():
                codes = cached[1]
            else:
                try:
                    html = await self._http.get_text(category.url)
                except ActionHttpError as err:
                    if err.retry_after is not None:
                        break
                    continue
                codes = {item.article_code for item in parse_product_cards(locale, html)
                         if item.article_code}
                self._category_members[key] = (monotonic() + 6 * 3600, codes)
            for code in codes:
                membership.setdefault(code, []).append(category.slug)
        return [replace(item, category_slugs=tuple(sorted(set(item.category_slugs) |
                        set(membership.get(item.article_code, []))))) for item in products]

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
        if self._app:
            try:
                self.offer_periods = await self._app.offer_periods(locale)
            except ActionHttpError:
                # A preview outage must not invalidate current-week website results.
                self.offer_periods = {}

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
        self.offer_sources = {}
        # The leaflet is an independent public source; a published promotion may have
        # more items than the initial SSR grid. Never count an unavailable preview as empty.
        for key, scope in (("current", "current_week"), ("next", "next_week")):
            if key == "next" and not include_next_week:
                continue
            promotion = self.offer_periods.get(key)
            if not promotion:
                self.offer_sources[scope] = "metadata_unavailable"
                continue
            try:
                products = await self._leaflets.products(locale, promotion, scope)
            except (ActionHttpError, TimeoutError) as err:
                _LOGGER.debug("Public leaflet unavailable for %s: %s", scope, err)
                self.offer_sources[scope] = "leaflet_unavailable"
                continue
            self.offer_sources[scope] = "leaflet" if products else "no_product_hotspots"
            items.extend(products)
        merged = {}
        for item in items:
            key = (item.deal_week_scope, item.article_code or item.url)
            old = merged.get(key)
            if old:
                # Keep the official storefront URL when known and enrich from the leaflet.
                item = replace(old, price=old.price if old.price is not None else item.price,
                    currency=old.currency or item.currency, valid_from=old.valid_from or item.valid_from,
                    valid_to=old.valid_to or item.valid_to, image_url=old.image_url or item.image_url)
            merged[key] = item
        return list(merged.values())

    async def enrich_missing_images(
        self,
        locale: LocaleInfo,
        products: list[ProductItem],
        *,
        max_requests: int = 120,
    ) -> list[ProductItem]:
        """Repair missing product photos from official detail pages.

        This is deliberately opt-in (the panel/Lovelace refresh button) so normal
        polling remains lightweight.  Only products without an image are fetched,
        requests are bounded and concurrent, and the result keeps no HTML payload.
        """
        candidates = [
            item for item in products
            if not item.image_url and item.url.startswith("https://www.action.com/")
        ][:max_requests]
        if not candidates:
            return list(products)
        semaphore = asyncio.Semaphore(8)

        async def fetch(item: ProductItem) -> ProductItem:
            async with semaphore:
                try:
                    html = await self._http.get_text(item.url)
                    image = parse_product_image(html)
                except (ActionHttpError, TimeoutError) as err:
                    _LOGGER.debug("Product image refresh failed for %s: %s", item.url, err)
                    return item
                return replace(item, image_url=image) if image else item

        refreshed = {item.url: result for item, result in zip(
            candidates, await asyncio.gather(*(fetch(item) for item in candidates))
        )}
        return [refreshed.get(item.url, item) for item in products]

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
        """Extension point for Action.com's Algolia search backend.

        TODO(next-entity): Extract the Algolia Application ID and public Search-Only API
        key from the JS bundle, then query index ``Production_products_{hreflang}`` with
        the relevant facet (e.g. ``new``) and map hits to :class:`ProductItem`. Enable by
        flipping ``USE_GRAPHQL_OR_ALGOLIA_API`` to ``True``. SSR parsing remains the
        fallback whenever the key rotates or the request is throttled.
        """
        _LOGGER.debug("Search-API branch not populated for %s (facet=%s)", locale.hreflang, facet)
        return []

    async def _fetch_next_week_deals_app_branch(self, locale: LocaleInfo) -> list[ProductItem]:
        """Extension point for next week's deals (exposed only in the Action.com mobile app).

        The public website shows the current week and redirects users to the app
        (``com.action.consumerapp``) for upcoming offers, so there is no SSR source for
        next week online.

        TODO(next-entity): If the mobile app's upcoming-deals endpoint is discovered,
        query it here and set ``ProductItem.deal_week_scope = "next_week"``.
        """
        # Only probe the official preview landing page, never guess private API routes.
        endpoints = await self._ensure_endpoints(locale)
        if not endpoints.preview_url:
            return []
        try:
            html = await self._http.get_text(endpoints.preview_url)
        except ActionHttpError:
            return []
        time_zone = await dt_util.async_get_time_zone("Europe/Berlin")
        if time_zone is None:
            _LOGGER.warning("Could not resolve Europe/Berlin time zone for Action.com preview")
            return []
        now = dt_util.now(time_zone)
        period = compute_weekly_deal_window(now)
        return parse_dated_preview(locale, html, period.valid_from)
