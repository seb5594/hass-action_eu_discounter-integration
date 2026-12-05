"""Abstract gateway contracts (Dependency Inversion Principle)."""

from __future__ import annotations

from typing import Protocol

from .models import (
    CategoryNode,
    DigitalReceiptDetail,
    DigitalReceiptSummary,
    LocaleInfo,
    MomentCollection,
    ProductItem,
    ProductRecall,
    StoreLocation,
)


class ActionCatalogGateway(Protocol):
    """Port for retrieving categories, moments, new arrivals, and weekly deals."""

    async def fetch_categories(self, locale: LocaleInfo) -> list[CategoryNode]:
        """Fetch top-level product categories for the given storefront."""

    async def enrich_categories(self, locale: LocaleInfo, products: list[ProductItem],
                                selected: set[str]) -> list[ProductItem]:
        """Associate products with verified category listings."""
        return products

    async def fetch_moments(self, locale: LocaleInfo) -> list[MomentCollection]:
        """Fetch seasonal/thematic collections."""

    async def fetch_new_arrivals(self, locale: LocaleInfo) -> list[ProductItem]:
        """Fetch newly listed products."""

    async def fetch_weekly_deals(
        self,
        locale: LocaleInfo,
        include_next_week: bool = False,
    ) -> list[ProductItem]:
        """Fetch current (and optionally next week) promotional deals."""


class ActionRecallGateway(Protocol):
    """Port for retrieving official product recall notices."""

    async def fetch_recalls(self, locale: LocaleInfo) -> list[ProductRecall]:
        """Fetch active recall notices from the locale's customer service pages."""


class ActionStoreLocatorGateway(Protocol):
    """Port for retrieving nearby Action.com store locations."""

    async def fetch_stores_near(
        self,
        locale: LocaleInfo,
        latitude: float,
        longitude: float,
        radius_km: float,
        limit: int,
    ) -> list[StoreLocation]:
        """Fetch stores near the given coordinates."""


class ActionAuthGateway(Protocol):
    """Port for authenticating a customer against 'My Action.com'."""

    async def authenticate(
        self,
        locale: LocaleInfo,
        username: str | None,
        password: str | None,
        session_cookie: str | None = None,
    ) -> bool:
        """Establish or validate an authenticated customer session."""

    @property
    def is_authenticated(self) -> bool:
        """Return True when a valid customer session is active."""


class ActionAccountGateway(Protocol):
    """Port for retrieving authenticated customer favorites and digital receipts."""

    async def fetch_favorites(self, locale: LocaleInfo) -> list[ProductItem]:
        """Fetch customer saved favorite products."""

    async def fetch_receipt_summaries(
        self,
        locale: LocaleInfo,
        max_receipts: int = 50,
    ) -> list[DigitalReceiptSummary]:
        """Fetch paginated digital receipt summaries."""

    async def fetch_receipt_detail(
        self,
        locale: LocaleInfo,
        summary: DigitalReceiptSummary,
        include_qr: bool = False,
    ) -> DigitalReceiptDetail:
        """Fetch line-item details and optionally probe the receipt QR payload."""
