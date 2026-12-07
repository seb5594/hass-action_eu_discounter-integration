"""Application use cases connecting domain logic with infrastructure gateways."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime

from ..domain.interfaces import (
    ActionAccountGateway,
    ActionAuthGateway,
    ActionCatalogGateway,
    ActionRecallGateway,
    ActionStoreLocatorGateway,
)
from ..domain.models import (
    AlertMatch,
    CategoryNode,
    DigitalReceiptDetail,
    DigitalReceiptSummary,
    LocaleInfo,
    MomentCollection,
    ProductItem,
    ProductRecall,
    ReceiptSearchHit,
    StoreLocation,
    UserAlertProfile,
    WeeklyDealPeriod,
)
from ..domain.services import (
    compute_weekly_deal_window,
    filter_receipts_by_query,
    match_products_for_profile,
    sort_stores_by_distance,
)


@dataclass(frozen=True, slots=True)
class CatalogSnapshot:
    """Aggregated storefront snapshot produced by SyncCatalogAndDealsUseCase."""

    locale: LocaleInfo
    deal_period: WeeklyDealPeriod
    categories: list[CategoryNode]
    moments: list[MomentCollection]
    new_arrivals: list[ProductItem]
    weekly_deals: list[ProductItem]
    recalls: list[ProductRecall]
    stores: list[StoreLocation]
    favorites: list[ProductItem]
    user_matches: dict[str, list[AlertMatch]]


class SyncCatalogAndDealsUseCase:
    """Synchronizes public storefront data, nearest stores, recalls, and user matches."""

    def __init__(
        self,
        catalog_gateway: ActionCatalogGateway,
        recall_gateway: ActionRecallGateway,
        store_gateway: ActionStoreLocatorGateway,
        auth_gateway: ActionAuthGateway,
        account_gateway: ActionAccountGateway,
    ) -> None:
        self._catalog = catalog_gateway
        self._recalls = recall_gateway
        self._stores = store_gateway
        self._auth = auth_gateway
        self._account = account_gateway

    async def execute(
        self,
        locale: LocaleInfo,
        home_lat: float,
        home_lon: float,
        radius_km: float,
        max_stores: int,
        profiles: list[UserAlertProfile],
        now: datetime,
    ) -> CatalogSnapshot:
        """Run a full synchronization cycle."""
        # Preview availability is independent of alert-profile configuration.
        # include_next_week = any(p.include_weekly_deals for p in profiles)
        include_next_week = True
        deal_period = compute_weekly_deal_window(now)

        categories = await self._catalog.fetch_categories(locale)
        moments = await self._catalog.fetch_moments(locale)
        new_arrivals = await self._catalog.fetch_new_arrivals(locale)
        weekly_deals = await self._catalog.fetch_weekly_deals(
            locale,
            include_next_week=include_next_week,
        )
        recalls = await self._recalls.fetch_recalls(locale)

        raw_stores = await self._stores.fetch_stores_near(
            locale=locale,
            latitude=home_lat,
            longitude=home_lon,
            radius_km=radius_km,
            limit=max_stores,
        )
        stores = sort_stores_by_distance(
            raw_stores,
            home_lat=home_lat,
            home_lon=home_lon,
            radius_km=radius_km,
            limit=max_stores,
        )

        favorites: list[ProductItem] = []
        if self._auth.is_authenticated:
            favorites = await self._account.fetch_favorites(locale)

        selected = {category.strip().casefold() for profile in profiles
                    for category in profile.categories if category.strip()}
        if selected:
            combined = await self._catalog.enrich_categories(locale, [*new_arrivals, *weekly_deals], selected)
            new_arrivals = combined[:len(new_arrivals)]
            weekly_deals = combined[len(new_arrivals):]
        combined_products = [*new_arrivals, *weekly_deals]
        user_matches: dict[str, list[AlertMatch]] = {}
        for profile in profiles:
            user_matches[profile.profile_id] = match_products_for_profile(
                combined_products,
                profile,
            )

        return CatalogSnapshot(
            locale=locale,
            deal_period=deal_period,
            categories=categories,
            moments=moments,
            new_arrivals=new_arrivals,
            weekly_deals=weekly_deals,
            recalls=recalls,
            stores=stores,
            favorites=favorites,
            user_matches=user_matches,
        )


@dataclass(frozen=True, slots=True)
class ReceiptSearchReport:
    """Search result with counts that distinguish empty data from no matches."""

    hits: list[ReceiptSearchHit]
    scanned_receipts: int
    scanned_items: int


class SearchReceiptsUseCase:
    """Searches digital receipts for a logged-in customer."""

    def __init__(
        self,
        auth_gateway: ActionAuthGateway,
        account_gateway: ActionAccountGateway,
    ) -> None:
        self._auth = auth_gateway
        self._account = account_gateway

    async def execute(
        self,
        locale: LocaleInfo,
        query: str,
        max_receipts: int = 50,
    ) -> list[ReceiptSearchHit]:
        """Search up to max_receipts digital receipts and return dated matches."""
        return (await self.execute_report(locale, query, max_receipts)).hits

    async def execute_report(
        self,
        locale: LocaleInfo,
        query: str,
        max_receipts: int = 0,
        on_receipt: Callable[[DigitalReceiptSummary, dict], Awaitable[None]] | None = None,
        on_summaries: Callable[[int], Awaitable[None]] | None = None,
        on_progress: Callable[[int, int, list[ReceiptSearchHit]], Awaitable[None]] | None = None,
    ) -> ReceiptSearchReport:
        """Scan receipts, optionally archiving each official receipt as it is read."""
        if not self._auth.is_authenticated:
            raise PermissionError(
                "Customer authentication is required to search digital receipts."
            )

        summaries = await self._account.fetch_receipt_summaries(
            locale=locale,
            max_receipts=max_receipts,
        )
        if on_summaries is not None:
            await on_summaries(len(summaries))
        details: list[DigitalReceiptDetail] = []
        scanned_items = 0
        for summary in summaries:
            fetch_record = getattr(self._account, "fetch_receipt_record", None)
            if on_receipt is not None and fetch_record is not None:
                detail, payload = await fetch_record(
                    locale, summary, include_qr=False
                )
                await on_receipt(detail.summary, payload)
            else:
                detail = await self._account.fetch_receipt_detail(locale, summary)
            details.append(detail)
            scanned_items += len(detail.line_items)
            if on_progress is not None:
                partial_hits = filter_receipts_by_query([detail], query)
                await on_progress(len(details), scanned_items, partial_hits)

        # return filter_receipts_by_query(details, query)
        return ReceiptSearchReport(
            hits=filter_receipts_by_query(details, query),
            scanned_receipts=len(details),
            scanned_items=scanned_items,
        )
