"""Pure domain logic functions for schedules, distances, matching, and receipt search."""

from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta

from .models import (
    AlertMatch,
    DigitalReceiptDetail,
    ProductItem,
    ReceiptSearchHit,
    StoreLocation,
    UserAlertProfile,
    WeeklyDealPeriod,
)

MAX_PREVIEW_LINES = 10

EARTH_RADIUS_KM = 6371.0088


def haversine_distance_km(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """Calculate great-circle distance in kilometers between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(EARTH_RADIUS_KM * c, 2)


def sort_stores_by_distance(
    stores: list[StoreLocation],
    home_lat: float,
    home_lon: float,
    radius_km: float | None = None,
    limit: int | None = None,
) -> list[StoreLocation]:
    """Attach calculated distance from home, filter by radius, and sort ascending."""
    enriched: list[StoreLocation] = []
    for store in stores:
        dist = haversine_distance_km(home_lat, home_lon, store.latitude, store.longitude)
        if radius_km is not None and dist > radius_km:
            continue
        enriched.append(
            StoreLocation(
                store_id=store.store_id,
                name=store.name,
                street=store.street,
                postal_code=store.postal_code,
                city=store.city,
                country_code=store.country_code,
                latitude=store.latitude,
                longitude=store.longitude,
                store_url=store.store_url,
                distance_km=dist,
                opening_hours=store.opening_hours,
            )
        )

    enriched.sort(key=lambda item: item.distance_km if item.distance_km is not None else 99999.0)
    if limit is not None and limit > 0:
        return enriched[:limit]
    return enriched


def compute_weekly_deal_window(now: datetime) -> WeeklyDealPeriod:
    """Compute the active Wednesday-to-Tuesday deal window and Tuesday 19:30 switch state.

    Action promotions run from Wednesday 00:00 until Tuesday 23:59, with website
    banners/feeds rolling over around Tuesday 19:30 for the upcoming Wednesday.
    """
    today = now.date()
    # Python weekday(): Monday=0, Tuesday=1, Wednesday=2, ..., Sunday=6
    days_since_wednesday = (today.weekday() - 2) % 7
    valid_from: date = today - timedelta(days=days_since_wednesday)
    valid_to: date = valid_from + timedelta(days=6)  # Tuesday

    changeover_dt = datetime.combine(valid_to, time(19, 30), tzinfo=now.tzinfo)
    is_changeover_window = today == valid_to and now >= changeover_dt

    next_changeover = (
        changeover_dt + timedelta(days=7) if now >= changeover_dt else changeover_dt
    )

    iso_year, iso_week, _ = valid_from.isocalendar()
    week_id = f"Promo{iso_year}Week{iso_week:02d}"

    return WeeklyDealPeriod(
        week_id=week_id,
        valid_from=valid_from,
        valid_to=valid_to,
        is_changeover_window=is_changeover_window,
        next_changeover_at=next_changeover,
    )


def match_products_for_profile(
    products: list[ProductItem],
    profile: UserAlertProfile,
) -> list[AlertMatch]:
    """Match catalog items against a user profile's keywords, categories, and scope."""
    normalized_keywords = tuple(
        kw.strip().lower() for kw in profile.keywords if kw.strip()
    )
    normalized_categories = {
        cat.strip().lower() for cat in profile.categories if cat.strip()
    }

    if not normalized_keywords and not normalized_categories:
        return []

    matches: list[AlertMatch] = []
    for product in products:
        if not _product_in_profile_scope(product, profile):
            continue

        haystack = " ".join(
            part
            for part in (
                product.title,
                product.article_code or "",
                product.ean or "",
                product.category_name or "",
            )
            if part
        ).lower()

        matched_kws = tuple(kw for kw in normalized_keywords if kw in haystack)
        prod_cat_slug = (product.category_slug or "").strip().lower()
        prod_cat_name = (product.category_name or "").strip().lower()
        matched_cat: str | None = None
        if prod_cat_slug in normalized_categories:
            matched_cat = product.category_slug
        elif prod_cat_name in normalized_categories:
            matched_cat = product.category_name

        if matched_kws or matched_cat is not None:
            matches.append(
                AlertMatch(
                    profile_id=profile.profile_id,
                    product=product,
                    matched_keywords=matched_kws,
                    matched_category=matched_cat,
                )
            )

    return matches


def _product_in_profile_scope(product: ProductItem, profile: UserAlertProfile) -> bool:
    """Check whether product status and week scope match the user's alert settings."""
    if product.is_new and profile.include_new_arrivals:
        return True

    if product.is_weekly_deal and profile.include_weekly_deals:
        if profile.deal_scope == "current_and_next_week":
            return True
        return product.deal_week_scope == "current_week"

    return False


def filter_receipts_by_query(
    receipts: list[DigitalReceiptDetail],
    query: str,
) -> list[ReceiptSearchHit]:
    """Search digital receipts by product keyword, article number, or EAN.

    Returns matching receipts ordered newest-first so users can immediately locate
    the purchase date required for defective item exchange or warranty claims.
    """
    normalized = query.strip().lower()
    if not normalized:
        return []

    hits: list[ReceiptSearchHit] = []
    for receipt in receipts:
        matched_lines = tuple(
            item
            for item in receipt.line_items
            if normalized in item.description.lower()
            or (item.article_code is not None and normalized in item.article_code.lower())
            or (item.ean is not None and normalized in item.ean.lower())
        )
        if matched_lines:
            hits.append(
                ReceiptSearchHit(
                    receipt_id=receipt.summary.receipt_id,
                    purchase_date=receipt.summary.purchase_date,
                    weekday_label=receipt.summary.weekday_label,
                    store_name=receipt.summary.store_name,
                    total_amount=receipt.summary.total_amount,
                    matched_items=matched_lines,
                )
            )

    hits.sort(key=lambda hit: hit.purchase_date, reverse=True)
    return hits


def render_match_digest(
    profile: UserAlertProfile,
    matches: list[AlertMatch],
    *,
    locale_country_name: str = "",
) -> tuple[str, str]:
    """Build a human-readable ``(title, message)`` pair for a profile's notification.

    The title identifies the profile ("Action alert for Alex"); the message lists up to
    :data:`MAX_PREVIEW_LINES` matched products as ``• Title (article code)``. This is the
    default rendering used when the profile's :class:`NotificationChannel` leaves the
    title/message templates empty.
    """
    label = profile.display_name
    scope_hint = f" · {locale_country_name}" if locale_country_name else ""
    if not matches:
        return (
            f"No new Action matches for {label}",
            "Nothing matched your watch list in this update cycle.",
        )
    title = f"Action alert for {label}{scope_hint}"

    lines: list[str] = []
    for match in matches[:MAX_PREVIEW_LINES]:
        product = match.product
        kind = "deal" if product.is_weekly_deal else "new" if product.is_new else "match"
        tag = f" [{product.article_code}]" if product.article_code else ""
        lines.append(f"• {product.title}{tag} ({kind})")

    if len(matches) > MAX_PREVIEW_LINES:
        lines.append(f"… and {len(matches) - MAX_PREVIEW_LINES} more.")
    return title, "\n".join(lines)
