"""Pure domain logic functions for schedules, distances, matching, and receipt search."""

from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta

from .models import (
    AlertMatch,
    DigitalReceiptDetail,
    MatchDigest,
    ProductItem,
    ReceiptSearchHit,
    StoreLocation,
    UserAlertProfile,
    WeeklyDealPeriod,
)

MAX_PREVIEW_LINES = 10

# Action.com's Android app package name, published at
# https://www.action.com/.well-known/assetlinks.json as the handler for
# ``delegate_permission/common.handle_all_urls``. iOS Universal Links are declared in
# ``/.well-known/apple-app-site-association`` under team ``J7UJY46V6B`` and cover every
# ``/{hreflang}/p/*``, ``/{hreflang}/c/*``, ``/{hreflang}/laden/*``, etc. path.
ANDROID_APP_PACKAGE = "com.action.consumerapp"


def build_android_intent_url(https_url: str) -> str:
    """Return an ``intent://`` URL that targets the Action.com Android app with a web fallback.

    A plain ``https://www.action.com/…`` link is already the right answer on every
    device: Android resolves it through the registered **App Link**, iOS through its
    **Universal Link**, so the native app opens when installed and the browser opens
    otherwise - with **no custom URL scheme**. Use this helper only for Android
    recipients where the standard https link has been hijacked by another app and never
    reaches the Action.com app (rare edge case for e.g. link-preview rewriters). The URL
    carries an explicit ``S.browser_fallback_url`` so devices without the app still
    reach the web version.
    """
    if not https_url.startswith("https://"):
        raise ValueError("build_android_intent_url expects an https:// URL")
    scheme_stripped = https_url[len("https://") :]
    return (
        f"intent://{scheme_stripped}#Intent;scheme=https;"
        f"package={ANDROID_APP_PACKAGE};"
        f"S.browser_fallback_url={https_url};end"
    )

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
                details_source=store.details_source,
            )
        )

    enriched.sort(key=lambda item: item.distance_km if item.distance_km is not None else 99999.0)
    if limit is not None and limit > 0:
        return enriched[:limit]
    return enriched


def compute_weekly_deal_window(now: datetime) -> WeeklyDealPeriod:
    """Compute the active Wednesday-to-Tuesday deal window and Tuesday 19:30 switch state.

    Action.com promotions run from Wednesday 00:00 until Tuesday 23:59, with website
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
    if not profile.enabled and not profile.show_in_panel:
        return []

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
        else:
            matched_cat = next((slug for slug in product.category_slugs
                                if slug.lower() in normalized_categories), None)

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
            return product.deal_week_scope in ("current_week", "next_week")
        return product.deal_week_scope == profile.deal_scope

    return False


def filter_receipts_by_query(
    receipts: list[DigitalReceiptDetail],
    query: str,
) -> list[ReceiptSearchHit]:
    """Search digital receipts by product keyword, article number, or EAN.

    Returns matching receipts ordered newest-first so users can immediately locate
    the purchase date required for defective item exchange or warranty claims.
    """
    # Previously, blank queries returned no results. They now browse every receipt.
    # normalized = query.strip().lower()
    # if not normalized:
    #     return []
    normalized = " ".join(query.casefold().split())
    terms = normalized.split()

    hits: list[ReceiptSearchHit] = []
    for receipt in receipts:
        matched_lines = tuple(
            item
            for item in receipt.line_items
            # Match all terms across product text and identifiers, regardless of case.
            if all(
                any(term in field.casefold() for field in (
                    item.description, item.article_code or "", item.ean or ""
                ))
                for term in terms
            )
        )
        if matched_lines or not terms:
            hits.append(
                ReceiptSearchHit(
                    receipt_id=receipt.summary.receipt_id,
                    purchase_date=receipt.summary.purchase_date,
                    weekday_label=receipt.summary.weekday_label,
                    store_name=receipt.summary.store_name,
                    total_amount=receipt.summary.total_amount,
                    matched_items=matched_lines,
                    currency=receipt.summary.currency,
                    store_id=receipt.summary.store_id,
                    purchase_time=receipt.summary.purchase_time,
                    store_street=receipt.summary.store_street,
                    store_postal_code=receipt.summary.store_postal_code,
                    store_city=receipt.summary.store_city,
                )
            )

    hits.sort(
        key=lambda hit: (
            hit.purchase_date,
            hit.purchase_time or "",
            hit.receipt_id,
        ),
        reverse=True,
    )
    return hits


def render_match_digest(
    profile: UserAlertProfile,
    matches: list[AlertMatch],
    *,
    locale_country_name: str = "",
) -> MatchDigest:
    """Build a notification-ready digest for a profile's current matches.

    Each matched product carries its action.com URL - the same URL that Action.com's Android
    App Links and iOS Universal Links are registered for, so a user tapping the link on
    a phone jumps straight into the Action.com app when installed, or the browser otherwise.
    No custom URL scheme is needed for that.

    The returned :class:`MatchDigest` carries three ready-to-use shapes:

    * ``message`` - plain text, one line per match, URL appended with an em dash.
      Safe for every channel (SMS, push, e-mail, generic notify services).
    * ``markdown`` - the same list as inline Markdown links ``[Title](url)``.
      Use for Telegram / Discord / Matrix / Slack destinations.
    * ``matches`` - a tuple of plain dicts (``title``, ``url``, ``article_code``,
      ``kind``) so a user's own Jinja template can lay the digest out differently.
    """
    label = profile.display_name
    scope_hint = f" · {locale_country_name}" if locale_country_name else ""

    if not matches:
        return MatchDigest(
            title=f"No new Action.com matches for {label}",
            message="Nothing matched your watch list in this update cycle.",
            markdown="_Nothing matched your watch list in this update cycle._",
            matches=(),
        )

    title = f"Action.com alert for {label}{scope_hint}"
    preview = matches[:MAX_PREVIEW_LINES]
    overflow = len(matches) - len(preview)

    plain_lines: list[str] = []
    markdown_lines: list[str] = []
    structured: list[dict[str, str | None]] = []
    for match in preview:
        product = match.product
        kind = "deal" if product.is_weekly_deal else "new" if product.is_new else "match"
        tag = f" [{product.article_code}]" if product.article_code else ""
        plain_lines.append(
            f"• {product.title}{tag} ({kind}) — {product.url}"
        )
        markdown_lines.append(
            f"• [{product.title}{tag}]({product.url}) ({kind})"
        )
        structured.append(
            {
                "title": product.title,
                "url": product.url,
                "article_code": product.article_code,
                "kind": kind,
            }
        )

    if overflow > 0:
        tail = f"… and {overflow} more."
        plain_lines.append(tail)
        markdown_lines.append(f"_… and {overflow} more._")

    return MatchDigest(
        title=title,
        message="\n".join(plain_lines),
        markdown="\n".join(markdown_lines),
        matches=tuple(structured),
    )
