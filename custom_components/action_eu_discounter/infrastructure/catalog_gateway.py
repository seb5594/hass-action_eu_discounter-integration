"""Catalog, weekly deals, moments, and product recall gateways."""

from __future__ import annotations

import logging
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..domain.interfaces import ActionCatalogGateway, ActionRecallGateway
from ..domain.models import (
    CategoryNode,
    LocaleInfo,
    MomentCollection,
    ProductItem,
    ProductRecall,
)
from .html_discovery import StorefrontEndpoints, discover_storefront_endpoints, extract_next_data
from .http_client import ActionHttpClient

_LOGGER = logging.getLogger(__name__)

# Branching toggle prepared for the next developer once GraphQL/Algolia keys are extracted.
USE_GRAPHQL_OR_ALGOLIA_API = False


class ActionWebCatalogGateway(ActionCatalogGateway, ActionRecallGateway):
    """Fetches Action catalog data via GraphQL/Algolia (branch) or HTML discovery."""

    def __init__(self, http_client: ActionHttpClient) -> None:
        self._http = http_client
        self._endpoints_cache: dict[str, StorefrontEndpoints] = {}

    async def _ensure_endpoints(self, locale: LocaleInfo) -> StorefrontEndpoints:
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
            return await self._fetch_products_via_graphql_branch(locale, kind="new_arrivals")

        endpoints = await self._ensure_endpoints(locale)
        if not endpoints.new_arrivals_url:
            _LOGGER.debug("No new arrivals URL discovered for %s", locale.hreflang)
            return []

        html = await self._http.get_text(endpoints.new_arrivals_url)
        return self._parse_product_listing_html(
            locale=locale,
            html=html,
            is_new=True,
            is_weekly_deal=False,
            deal_week_scope="current_week",
        )

    async def fetch_weekly_deals(
        self,
        locale: LocaleInfo,
        include_next_week: bool = False,
    ) -> list[ProductItem]:
        items: list[ProductItem] = []

        if USE_GRAPHQL_OR_ALGOLIA_API:
            items.extend(await self._fetch_products_via_graphql_branch(locale, kind="weekly_deals"))
        else:
            endpoints = await self._ensure_endpoints(locale)
            if endpoints.weekly_deals_url:
                html = await self._http.get_text(endpoints.weekly_deals_url)
                items.extend(
                    self._parse_product_listing_html(
                        locale=locale,
                        html=html,
                        is_new=False,
                        is_weekly_deal=True,
                        deal_week_scope="current_week",
                    )
                )

        if include_next_week:
            # Next-week deals are exposed in the Android/iOS app ('com.action.consumerapp')
            # while the public website redirects users to download the app.
            items.extend(await self._fetch_next_week_deals_app_branch(locale))

        return items

    async def fetch_recalls(self, locale: LocaleInfo) -> list[ProductRecall]:
        endpoints = await self._ensure_endpoints(locale)
        if not endpoints.recalls_url:
            _LOGGER.debug("No recalls URL discovered for %s", locale.hreflang)
            return []

        html = await self._http.get_text(endpoints.recalls_url)
        return self._parse_recalls_html(locale, html)

    async def _fetch_products_via_graphql_branch(
        self,
        locale: LocaleInfo,
        kind: str,
    ) -> list[ProductItem]:
        """Branch stub for Action's Apollo GraphQL / Algolia search backend.

        TODO(next-entity):
        1. Inspect the JS bundles inside '2. Startseite ..._files/' for the exact
           GraphQL endpoint (reported externally as 'clientapi.prod.sothelabs.com')
           and Algolia App-ID / public Search-Only API key.
        2. Implement the GraphQL query or Algolia index request parameterized by
           locale.hreflang (and market currency) and return normalized ProductItem objects.
        """
        _LOGGER.debug(
            "GraphQL/Algolia branch not yet populated for %s (%s)",
            locale.hreflang,
            kind,
        )
        return []

    async def _fetch_next_week_deals_app_branch(self, locale: LocaleInfo) -> list[ProductItem]:
        """Branch stub for next week's deals (available in Action mobile app).

        TODO(next-entity):
        Action's website only shows current week deals and directs users to the
        Action app for next week's flyer/offers. If the mobile app API endpoint
        for next week's promotions is discovered (e.g. publications.action.com or
        consumer app GraphQL query with next-week promo ID), query it here and
        set ProductItem.deal_week_scope = 'next_week'.
        """
        _LOGGER.debug(
            "Next-week deals requested for %s, but mobile-app API branch is not configured.",
            locale.hreflang,
        )
        return []

    def _parse_product_listing_html(
        self,
        locale: LocaleInfo,
        html: str,
        is_new: bool,
        is_weekly_deal: bool,
        deal_week_scope: str,
    ) -> list[ProductItem]:
        """Parse product cards from __NEXT_DATA__ or fallback anchor patterns.

        TODO(next-entity): Refine CSS / data-testid selectors using the saved HTML dumps
        for exact price, category badge, and 7-digit article_code extraction.
        """
        next_data = extract_next_data(html)
        if next_data:
            # TODO(next-entity): Map exact props.pageProps product array keys from __NEXT_DATA__.
            _LOGGER.debug("__NEXT_DATA__ detected on %s listing page", locale.hreflang)

        soup = BeautifulSoup(html, "html.parser")
        products: list[ProductItem] = []
        seen_urls: set[str] = set()
        product_link_re = re.compile(rf"^/{re.escape(locale.hreflang)}/p/", re.IGNORECASE)

        for anchor in soup.find_all("a", href=True):
            href = anchor["href"].strip()
            if not product_link_re.search(href):
                continue
            abs_url = urljoin(locale.base_url, href)
            if abs_url in seen_urls:
                continue
            seen_urls.add(abs_url)

            title = " ".join(anchor.get_text(" ", strip=True).split())
            if not title:
                continue

            code_match = re.search(r"-(\d{7})/?$", href)
            article_code = code_match.group(1) if code_match else None

            products.append(
                ProductItem(
                    title=title,
                    url=abs_url,
                    article_code=article_code,
                    currency=locale.currency,
                    is_new=is_new,
                    is_weekly_deal=is_weekly_deal,
                    deal_week_scope=deal_week_scope,
                )
            )
        return products

    def _parse_recalls_html(self, locale: LocaleInfo, html: str) -> list[ProductRecall]:
        """Extract recall notices and asset.action.com PDF links from the recall page.

        Observed structure on de-de/kundendienstseite/wichtige-produktinformation/:
        - Product Name & Brand
        - 7-digit Action Item Code
        - Sales Period
        - 13-digit EAN Code
        - Batch Number or Best-Before Date
        - PDF link hosted on asset.action.com
        """
        soup = BeautifulSoup(html, "html.parser")
        recalls: list[ProductRecall] = []
        seen_pdfs: set[str] = set()

        for anchor in soup.find_all("a", href=True):
            href = anchor["href"].strip()
            if "asset.action.com" not in href or not href.lower().endswith(".pdf"):
                continue
            if href in seen_pdfs:
                continue
            seen_pdfs.add(href)

            card = anchor.find_parent(["article", "div", "section", "li"]) or anchor
            text_blob = " ".join(card.get_text(" ", strip=True).split())
            heading = card.find(["h2", "h3", "h4", "strong"])
            title = (
                " ".join(heading.get_text(" ", strip=True).split())
                if heading
                else text_blob[:120]
            )

            ean_match = re.search(r"\b(\d{13})\b", text_blob)
            code_match = re.search(r"\b(\d{7})\b", text_blob)

            recalls.append(
                ProductRecall(
                    title=title or "Product Recall Notice",
                    article_code=code_match.group(1) if code_match else None,
                    ean=ean_match.group(1) if ean_match else None,
                    sales_period=None,
                    batch_or_best_before=None,
                    detail_url=href,
                    pdf_url=href,
                )
            )

        return recalls
