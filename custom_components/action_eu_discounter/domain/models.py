"""Pure domain models for the Action Discounter integration."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True, slots=True)
class LocaleInfo:
    """Represents a supported Action regional storefront."""

    hreflang: str
    country_code: str
    language_code: str
    country_name: str
    base_url: str
    currency: str | None = None


@dataclass(frozen=True, slots=True)
class CategoryNode:
    """Represents a product category discovered from a regional storefront."""

    slug: str
    name: str
    url: str
    parent_slug: str | None = None


@dataclass(frozen=True, slots=True)
class MomentCollection:
    """Represents a seasonal/thematic highlight collection."""

    slug: str
    name: str
    url: str


@dataclass(frozen=True, slots=True)
class ProductItem:
    """Represents a catalog product, new arrival, or weekly deal item."""

    title: str
    url: str
    article_code: str | None = None
    ean: str | None = None
    price: float | None = None
    currency: str | None = None
    category_slug: str | None = None
    category_name: str | None = None
    is_new: bool = False
    is_weekly_deal: bool = False
    deal_week_scope: str = "current_week"  # 'current_week' or 'next_week'
    valid_from: date | None = None
    valid_to: date | None = None
    image_url: str | None = None


@dataclass(frozen=True, slots=True)
class WeeklyDealPeriod:
    """Describes the active Wednesday-to-Tuesday promotion cycle."""

    week_id: str
    valid_from: date
    valid_to: date
    is_changeover_window: bool
    next_changeover_at: datetime


@dataclass(frozen=True, slots=True)
class ProductRecall:
    """Represents an official product recall notice."""

    title: str
    article_code: str | None
    ean: str | None
    sales_period: str | None
    batch_or_best_before: str | None
    detail_url: str
    pdf_url: str | None = None


@dataclass(frozen=True, slots=True)
class StoreLocation:
    """Represents a physical Action retail store."""

    store_id: str
    name: str
    street: str
    postal_code: str
    city: str
    country_code: str
    latitude: float
    longitude: float
    store_url: str
    distance_km: float | None = None
    opening_hours: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class UserAlertProfile:
    """User-specific alert preferences tied to a Home Assistant person entity."""

    person_entity_id: str
    keywords: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    include_new_arrivals: bool = True
    include_weekly_deals: bool = True
    deal_scope: str = "current_week"


@dataclass(frozen=True, slots=True)
class AlertMatch:
    """Represents a product matched against a configured user profile."""

    person_entity_id: str
    product: ProductItem
    matched_keywords: tuple[str, ...] = ()
    matched_category: str | None = None


@dataclass(frozen=True, slots=True)
class DigitalReceiptLineItem:
    """Single purchased line item inside a digital receipt."""

    description: str
    article_code: str | None = None
    ean: str | None = None
    quantity: float = 1.0
    unit_price: float | None = None
    total_price: float | None = None


@dataclass(frozen=True, slots=True)
class DigitalReceiptSummary:
    """Summary entry from the 'My Digital Receipts' overview list."""

    receipt_id: str
    purchase_date: date
    weekday_label: str
    store_name: str
    total_amount: float
    currency: str | None = None
    detail_url: str = ""


@dataclass(frozen=True, slots=True)
class DigitalReceiptDetail:
    """Full receipt details including line items."""

    summary: DigitalReceiptSummary
    line_items: tuple[DigitalReceiptLineItem, ...] = ()
    barcode: str | None = None


@dataclass(frozen=True, slots=True)
class ReceiptSearchHit:
    """Result item returned by the digital receipt search service."""

    receipt_id: str
    purchase_date: date
    weekday_label: str
    store_name: str
    total_amount: float
    matched_items: tuple[DigitalReceiptLineItem, ...]
