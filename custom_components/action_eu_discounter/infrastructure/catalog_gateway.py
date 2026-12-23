"""Catalog, weekly deals, moments, and product recall gateways (public, no account)."""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import date
from time import monotonic
from urllib.parse import urlencode, urlsplit

from homeassistant.util import dt as dt_util

from ..compat import async_get_time_zone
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
    parse_listing_products,
    parse_next_page_url,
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

# Listings show about 24 products per page (weekly deals: ~7 pages, new arrivals: ~10).
# The cap keeps a changed page layout from turning into an endless crawl.
MAX_LISTING_PAGES = 15
# Product pages sit behind a bot challenge, but the storefront search answers several
# article numbers at once with the same product objects as the listings. It completes
# offers that only the leaflet knows; a looked-up article is reused for a day.
SEARCH_BATCH_SIZE = 20
SEARCH_CACHE_SECONDS = 24 * 3600
# Fields a second source may fill in when the first source did not know them.
_MERGE_FIELDS = (
    "price",
    "currency",
    "regular_price",
    "unit_price",
    "description",
    "brand",
    "image_url",
    "ean",
    "valid_from",
    "valid_to",
)
# Facts the storefront search adds to a leaflet offer. Prices are handled separately,
# because the search shows today's price, not the one of a coming offer week.
_SEARCH_FIELDS = ("image_url", "description", "brand", "ean")
_OFFER_PERIOD_BY_SCOPE = {"current_week": "current", "next_week": "next"}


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
        # Last complete result per listing URL, see ``_fetch_listing``.
        self._complete_listings: dict[str, tuple[ProductItem, ...]] = {}
        self._search_cache: dict[tuple[str, str], tuple[float, ProductItem | None]] = {}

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
                codes = {item.article_code for item in parse_listing_products(locale, html)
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

        return await self._fetch_listing(locale, endpoints.new_arrivals_url, is_new=True)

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
                items.extend(
                    await self._fetch_listing(
                        locale,
                        endpoints.weekly_deals_url,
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
        merged: dict[tuple[str, str], ProductItem] = {}
        for item in items:
            key = (item.deal_week_scope, item.article_code or item.url)
            # The storefront listing comes first; the leaflet only adds what it lacks.
            merged[key] = _merge_product(merged[key], item) if key in merged else item
        products = [_with_offer_dates(item, self.offer_periods) for item in merged.values()]
        return await self._complete_from_search(locale, products)

    async def enrich_missing_images(
        self,
        locale: LocaleInfo,
        products: list[ProductItem],
    ) -> list[ProductItem]:
        """Look up photos that are still missing, ignoring the search cache.

        Used by the explicit refresh buttons; regular polling completes leaflet offers
        in ``fetch_weekly_deals`` and answers repeated lookups from the cache.
        """
        return await self._complete_from_search(locale, products, refresh=True)

    async def _fetch_listing(self, locale: LocaleInfo, url: str, **flags) -> list[ProductItem]:
        """Read every page of a product listing by following its own ``rel="next"`` link.

        Pages are requested one after another. A failing follow-up page must not shrink
        the list, because product alerts would report the missing items again once they
        are back; ``_recover_listing`` decides what to return in that case.
        """
        products: dict[str, ProductItem] = {}
        visited: set[str] = set()
        page_url = url
        for page in range(1, MAX_LISTING_PAGES + 1):
            try:
                html = await self._http.get_text(page_url)
            except ActionHttpError as err:
                if page == 1:
                    raise
                _LOGGER.debug("Listing page %s unavailable: %s", page_url, err)
                return self._recover_listing(url, products)
            visited.add(page_url)
            page_items = parse_listing_products(locale, html, **flags)
            for item in page_items:
                products.setdefault(item.article_code or item.url, item)
            next_url = parse_next_page_url(html, page_url)
            if not page_items or next_url is None or next_url in visited:
                break
            page_url = next_url
        else:
            _LOGGER.debug("Stopped reading %s after %d pages", url, MAX_LISTING_PAGES)
        complete = tuple(products.values())
        self._complete_listings[url] = complete
        return list(complete)

    def _recover_listing(self, url: str, partial: dict[str, ProductItem]) -> list[ProductItem]:
        """Prefer the last complete list while it still contains every product read now.

        After a weekly changeover the first pages differ from the stored list; then the
        partial but current result is the better answer.
        """
        previous = self._complete_listings.get(url, ())
        known = {item.article_code or item.url for item in previous}
        if previous and set(partial) <= known:
            return list(previous)
        return list(partial.values())

    async def _complete_from_search(
        self,
        locale: LocaleInfo,
        products: list[ProductItem],
        *,
        refresh: bool = False,
    ) -> list[ProductItem]:
        """Add photo and product facts to offers that only the leaflet knows."""
        codes = sorted({
            item.article_code for item in products if item.article_code and not item.image_url
        })
        if not codes:
            return list(products)
        found = await self._search_products(locale, codes, refresh=refresh)
        return [
            _with_search_details(item, found.get(item.article_code or ""))
            if not item.image_url else item
            for item in products
        ]

    async def _search_products(
        self,
        locale: LocaleInfo,
        codes: list[str],
        *,
        refresh: bool,
    ) -> dict[str, ProductItem]:
        """Resolve article numbers through the storefront search, batched and cached."""
        now = monotonic()
        found: dict[str, ProductItem] = {}
        pending: list[str] = []
        for code in codes:
            cached = self._search_cache.get((locale.hreflang, code))
            if refresh or cached is None or cached[0] <= now:
                pending.append(code)
            elif cached[1] is not None:
                found[code] = cached[1]
        for start in range(0, len(pending), SEARCH_BATCH_SIZE):
            batch = pending[start:start + SEARCH_BATCH_SIZE]
            url = f"{locale.base_url}search/?{urlencode({'q': ' '.join(batch)})}"
            try:
                html = await self._http.get_text(url)
            except ActionHttpError as err:
                _LOGGER.debug("Storefront search unavailable for %s: %s", locale.hreflang, err)
                break
            results = {item.article_code: item for item in parse_listing_products(locale, html)}
            for code in batch:
                # Unknown articles are remembered as well, so they are not asked for again.
                self._search_cache[(locale.hreflang, code)] = (
                    now + SEARCH_CACHE_SECONDS,
                    results.get(code),
                )
                if code in results:
                    found[code] = results[code]
        self._search_cache = {
            key: value for key, value in self._search_cache.items() if value[0] > now
        }
        return found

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
        time_zone = await async_get_time_zone("Europe/Berlin")
        if time_zone is None:
            _LOGGER.warning("Could not resolve Europe/Berlin time zone for Action.com preview")
            return []
        now = dt_util.now(time_zone)
        period = compute_weekly_deal_window(now)
        return parse_dated_preview(locale, html, period.valid_from)


def _merge_product(
    base: ProductItem,
    extra: ProductItem,
    fields: tuple[str, ...] = _MERGE_FIELDS,
) -> ProductItem:
    """Fill the fields ``base`` does not know from a second source of the same product."""
    changes = {
        name: getattr(extra, name)
        for name in fields
        if getattr(base, name) is None and getattr(extra, name) is not None
    }
    return replace(base, **changes) if changes else base


def _with_offer_dates(item: ProductItem, offer_periods: dict) -> ProductItem:
    """Give listed deals the official dates of their offer week."""
    period = offer_periods.get(_OFFER_PERIOD_BY_SCOPE.get(item.deal_week_scope, ""))
    if not item.is_weekly_deal or item.valid_from or not period:
        return item
    return replace(
        item,
        valid_from=date.fromisoformat(period["valid_from"]),
        valid_to=date.fromisoformat(period["valid_to"]),
    )


def _with_search_details(item: ProductItem, found: ProductItem | None) -> ProductItem:
    """Complete an offer with the storefront's photo, facts and usual price."""
    if found is None:
        return item
    completed = _merge_product(item, found, _SEARCH_FIELDS)
    changes: dict[str, object] = {}
    if urlsplit(item.url).netloc != urlsplit(found.url).netloc:
        # Leaflet-only offers may point at the leaflet viewer; prefer the product page.
        changes["url"] = found.url
    if item.price is None and item.deal_week_scope == "current_week":
        changes["price"] = found.price
    offer_price = changes.get("price", item.price)
    if found.price == offer_price and item.unit_price is None:
        changes["unit_price"] = found.unit_price
    usual_price = max(
        (price for price in (found.regular_price, found.price) if price is not None),
        default=None,
    )
    if (
        item.regular_price is None
        and offer_price is not None
        and usual_price is not None
        and usual_price > offer_price
    ):
        changes["regular_price"] = usual_price
    return replace(completed, **changes) if changes else completed
