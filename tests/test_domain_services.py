"""Unit tests for the pure Python domain layer and locale registry."""

from __future__ import annotations

from datetime import UTC, date, datetime

from custom_components.action_eu_discounter.domain.models import (
    DigitalReceiptDetail,
    DigitalReceiptLineItem,
    DigitalReceiptSummary,
    ProductItem,
    StoreLocation,
    UserAlertProfile,
)
from custom_components.action_eu_discounter.domain.services import (
    compute_weekly_deal_window,
    filter_receipts_by_query,
    haversine_distance_km,
    match_products_for_profile,
    sort_stores_by_distance,
)
from custom_components.action_eu_discounter.infrastructure.locale_registry import (
    LOCALE_REGISTRY,
    resolve_hreflang_from_context,
)


def test_all_twenty_locales_registered() -> None:
    assert len(LOCALE_REGISTRY) == 20
    assert LOCALE_REGISTRY["de-de"].base_url == "https://www.action.com/de-de/"
    assert LOCALE_REGISTRY["nl-nl"].currency == "EUR"


def test_resolve_hreflang_from_home_zone_and_timezone() -> None:
    assert resolve_hreflang_from_context(50.1109, 8.6821, "DE", "de") == "de-de"
    assert resolve_hreflang_from_context(48.2082, 16.3738, "AT", "de") == "de-at"
    assert resolve_hreflang_from_context(46.2044, 6.1432, "CH", "fr") == "fr-ch"
    assert resolve_hreflang_from_context(None, None, None, None, "Europe/Warsaw") == "pl-pl"


def test_weekly_deal_window_wednesday_to_tuesday_and_tuesday_changeover() -> None:
    before_switch = datetime(2026, 11, 24, 19, 29, tzinfo=UTC)
    win_before = compute_weekly_deal_window(before_switch)
    assert win_before.valid_from == date(2026, 11, 18)
    assert win_before.valid_to == date(2026, 11, 24)
    assert win_before.week_id == "Promo2026Week47"
    assert win_before.is_changeover_window is False

    after_switch = datetime(2026, 11, 24, 19, 35, tzinfo=UTC)
    win_after = compute_weekly_deal_window(after_switch)
    assert win_after.is_changeover_window is True


def test_match_products_for_multi_user_profile() -> None:
    products = [
        ProductItem(
            title="LSC Smart Connect Outdoor Camera",
            url="https://www.action.com/de-de/p/lsc-cam/",
            category_slug="multimedia",
            is_weekly_deal=True,
            deal_week_scope="current_week",
        ),
        ProductItem(
            title="Battletron Gaming Mouse",
            url="https://www.action.com/de-de/p/battletron/",
            category_slug="multimedia",
            is_weekly_deal=True,
            deal_week_scope="next_week",
        ),
        ProductItem(
            title="Durstloescher Multivitamin",
            url="https://www.action.com/de-de/p/durstloescher/",
            category_slug="essen--trinken",
            is_new=True,
        ),
    ]

    profile_current_only = UserAlertProfile(
        profile_id="alex",
        nickname="Alex",
        person_entity_id="person.alex",
        keywords=("lsc", "battletron"),
        include_new_arrivals=False,
        include_weekly_deals=True,
        deal_scope="current_week",
    )
    matches = match_products_for_profile(products, profile_current_only)
    assert len(matches) == 1
    assert matches[0].product.title.startswith("LSC Smart")
    assert matches[0].profile_id == "alex"

    profile_with_next_and_cat = UserAlertProfile(
        profile_id="sam",
        nickname="Sam",
        keywords=("battletron",),
        categories=("essen--trinken",),
        include_new_arrivals=True,
        include_weekly_deals=True,
        deal_scope="current_and_next_week",
    )
    matches_sam = match_products_for_profile(products, profile_with_next_and_cat)
    assert len(matches_sam) == 2


def test_keywords_also_match_brand_and_description() -> None:
    products = [
        ProductItem(
            title="Smarte Deckenleuchte",
            url="https://www.action.com/de-de/p/3226886/smarte-deckenleuchte/",
            brand="LSC Smart Connect",
            description="44 x 26 cm | 1.310 lm",
            is_new=True,
        ),
        ProductItem(
            title="Royal Leerdam Sektgläser",
            url="https://www.action.com/de-de/p/3206149/royal-leerdam-sektglaser/",
            description="3 Stück | 210 ml",
            is_new=True,
        ),
    ]
    brand_profile = UserAlertProfile(profile_id="a", nickname="A", keywords=("lsc",))
    size_profile = UserAlertProfile(profile_id="b", nickname="B", keywords=("210 ml",))
    assert [m.product.title for m in match_products_for_profile(products, brand_profile)] == [
        "Smarte Deckenleuchte"
    ]
    assert [m.product.title for m in match_products_for_profile(products, size_profile)] == [
        "Royal Leerdam Sektgläser"
    ]


def test_filter_receipts_by_query_returns_newest_dates_first() -> None:
    r1 = DigitalReceiptDetail(
        summary=DigitalReceiptSummary(
            receipt_id="rec-1",
            purchase_date=date(2026, 10, 12),
            weekday_label="Monday",
            store_name="Frankfurt Zeil",
            total_amount=14.95,
        ),
        line_items=(
            DigitalReceiptLineItem(
                description="LSC Smart Plug",
                article_code="3225277",
                total_price=7.95,
            ),
        ),
    )
    r2 = DigitalReceiptDetail(
        summary=DigitalReceiptSummary(
            receipt_id="rec-2",
            purchase_date=date(2026, 11, 20),
            weekday_label="Friday",
            store_name="Frankfurt Skyline",
            total_amount=22.10,
        ),
        line_items=(
            DigitalReceiptLineItem(
                description="USB-C Cable 2m",
                article_code="3219999",
                total_price=3.99,
            ),
            DigitalReceiptLineItem(
                description="LSC LED Strip",
                article_code="3225888",
                total_price=12.95,
            ),
        ),
    )

    hits = filter_receipts_by_query([r1, r2], "lsc")
    assert [hit.purchase_date for hit in hits] == [date(2026, 11, 20), date(2026, 10, 12)]

    code_hits = filter_receipts_by_query([r1, r2], "3225277")
    assert len(code_hits) == 1
    assert code_hits[0].receipt_id == "rec-1"


def test_filter_receipts_orders_same_date_by_purchase_time() -> None:
    receipts = [
        DigitalReceiptDetail(
            summary=DigitalReceiptSummary(
                receipt_id=f"rec-{time.replace(':', '')}",
                purchase_date=date(2026, 12, 3),
                weekday_label="Thursday",
                store_name="Offenbach",
                total_amount=1.0,
                purchase_time=time,
            ),
            line_items=(DigitalReceiptLineItem(description="WiFi adapter"),),
        )
        for time in ("17:38", "19:45", "18:03")
    ]

    hits = filter_receipts_by_query(receipts, "wifi")

    assert [hit.purchase_time for hit in hits] == ["19:45", "18:03", "17:38"]


def test_haversine_and_store_sorting() -> None:
    dist = haversine_distance_km(50.1109, 8.6821, 50.1155, 8.6842)
    assert 0.4 < dist < 0.7

    far_store = StoreLocation(
        "2", "Far", "Street 2", "60313", "Frankfurt", "DE", 50.20, 8.70, ""
    )
    near_store = StoreLocation(
        "1", "Near", "Street 1", "60311", "Frankfurt", "DE", 50.112, 8.683, ""
    )
    sorted_stores = sort_stores_by_distance(
        [far_store, near_store], 50.1109, 8.6821, radius_km=15.0
    )
    assert [s.store_id for s in sorted_stores] == ["1", "2"]
