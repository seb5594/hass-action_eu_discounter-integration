"""Pure domain models for the Action.com Non-Food-Discounter integration."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True, slots=True)
class LocaleInfo:
    """Represents a supported Action.com regional storefront."""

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
    is_new: bool = False
    is_weekly_deal: bool = False
    deal_week_scope: str = "current_week"  # 'current_week' or 'next_week'
    valid_from: date | None = None
    valid_to: date | None = None
    image_url: str | None = None
    category_slugs: tuple[str, ...] = ()
    # Short facts shown below the title on Action.com, e.g. "250 ml | Verschiedene Farben".
    description: str | None = None
    brand: str | None = None
    # The usual price while the product is on offer; only set when it is higher than ``price``.
    regular_price: float | None = None
    # Price per kilogram, litre or piece as Action.com formats it, e.g. "4,40 €/l".
    unit_price: str | None = None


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
    """Represents a physical Action.com retail store."""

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
    details_source: str | None = None


@dataclass(frozen=True, slots=True)
class NotificationChannel:
    """Custom notification channel a profile sends matches through.

    ``service`` is a Home Assistant service identifier (``notify.mobile_app_alex``,
    ``script.notify_partner``, ``telegram_bot.send_message``, ...). ``data_template`` is a
    dict of extra fields whose string values may contain Jinja placeholders that the
    integration fills before the service call. Two variables are always available to the
    templates: ``{{ title }}`` and ``{{ message }}``.
    """

    service: str
    data_template: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class UserAlertProfile:
    """User-specific alert preferences.

    A profile MUST have a stable ``profile_id`` and SHOULD have a human-friendly
    ``nickname``. Binding a Home Assistant ``person`` entity is optional: profiles can also
    stand alone (e.g. for a partner or a friend who has no HA account) and still receive
    matches through their own :class:`NotificationChannel`.
    """

    profile_id: str
    nickname: str = ""
    person_entity_id: str | None = None
    keywords: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    include_new_arrivals: bool = True
    include_weekly_deals: bool = True
    deal_scope: str = "current_week"
    channel: NotificationChannel | None = None
    notification_actions: tuple[dict, ...] = ()
    auto_notify: bool = False
    enabled: bool = True
    # Keep matching products visible in the Action.com panel even when alert
    # notifications are paused for this profile.
    show_in_panel: bool = False

    @property
    def display_name(self) -> str:
        """Human-friendly label used in UI and sensor names."""
        return self.nickname or self.person_entity_id or self.profile_id

    @property
    def entity_slug(self) -> str:
        """Alphanumeric slug derived from the profile id, safe for entity object ids."""
        cleaned = "".join(ch if ch.isalnum() else "_" for ch in self.profile_id).strip("_")
        return cleaned or "profile"


@dataclass(frozen=True, slots=True)
class AlertMatch:
    """Represents a product matched against a configured user profile."""

    profile_id: str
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
    is_offer: bool = False
    formatted_total_price: str | None = None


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
    # Optional fields are populated when Action.com exposes them in the receipt
    # contract (or when the public store-details API can enrich a store ID).
    store_id: str | None = None
    purchase_time: str | None = None
    store_street: str | None = None
    store_postal_code: str | None = None
    store_city: str | None = None
    store_address: str | None = None
    date_time_format: str | None = None
    formatted_total_amount: str | None = None


@dataclass(frozen=True, slots=True)
class DigitalReceiptVat:
    """VAT totals exactly as supplied for one receipt tax rate."""

    percentage: str | None = None
    vat_amount: float | None = None
    total_including_vat: float | None = None
    total_excluding_vat: float | None = None


@dataclass(frozen=True, slots=True)
class DigitalReceiptDetail:
    """Full receipt details including line items."""

    summary: DigitalReceiptSummary
    line_items: tuple[DigitalReceiptLineItem, ...] = ()
    barcode: str | None = None
    qr_code: str | None = None
    barcode_svg: str | None = None
    receipt_number: str | None = None
    total_quantity: float | None = None
    subtotal_amount: float | None = None
    employee_discount_amount: float | None = None
    other_discount_amount: float | None = None
    vat_breakdown: tuple[DigitalReceiptVat, ...] = ()
    payment_methods: tuple[str, ...] = ()
    membership_id: str | None = None
    warranty_years: float | None = None
    returnable: bool | None = None
    return_days: int | None = None
    return_days_left: int | None = None
    last_return_date: str | None = None


@dataclass(frozen=True, slots=True)
class MatchDigest:
    """Human-readable + structured rendering of a profile's current matches.

    The default ``message`` is plain text with one line per match, URL appended, which
    stays readable in any channel (SMS, e-mail, push). ``markdown`` offers the same list
    as inline links for Markdown-aware destinations (Telegram, Discord, Matrix, Slack).
    ``matches`` keeps the structured data so a user's own template can lay the digest
    out differently.
    """

    title: str
    message: str
    markdown: str
    matches: tuple[dict[str, str | None], ...]


@dataclass(frozen=True, slots=True)
class ReceiptSearchHit:
    """Result item returned by the digital receipt search service."""

    receipt_id: str
    purchase_date: date
    weekday_label: str
    store_name: str
    total_amount: float
    matched_items: tuple[DigitalReceiptLineItem, ...]
    currency: str | None = None
    store_id: str | None = None
    purchase_time: str | None = None
    store_street: str | None = None
    store_postal_code: str | None = None
    store_city: str | None = None
