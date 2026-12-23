"""Unit tests for the language-agnostic storefront parsers.

Fixtures under ``tests/fixtures/`` are trimmed real responses captured from
``www.action.com/de-de`` so the parsers are verified against the actual markup.
"""

from __future__ import annotations

import json
from pathlib import Path

from custom_components.action_eu_discounter.infrastructure import html_discovery as discovery
from custom_components.action_eu_discounter.infrastructure.locale_registry import get_locale

FIXTURES = Path(__file__).resolve().parent / "fixtures"
LOCALE = get_locale("de-de")


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _flight_page(*products: dict) -> str:
    """Wrap product objects the way a listing page streams them."""
    lines = "".join(
        f'{index:x}:["$","$L1f",null,{json.dumps({"product": product})}]\n'
        for index, product in enumerate(products, start=1)
    )
    return f"<script>self.__next_f.push({json.dumps([1, lines])})</script>"


def _product(code: str = "3206149", **overrides) -> dict:
    product = {
        "code": code,
        "href": f"https://www.action.com/de-de/p/{code}/beispiel/",
        "title": "Beispielartikel",
        "image": f"https://asset.action.com/image/upload/{code}_abc",
        "price": {"currencyCode": "EUR", "current": {"amount": 2.99, "formatted": "2,99 €"}},
    }
    product.update(overrides)
    return product


def test_flight_payload_decoder_unescapes_chunks() -> None:
    html = '<script>self.__next_f.push([1,"hello \\"world\\" \\u00e4"])</script>'
    assert discovery.extract_flight_payload(html) == 'hello "world" ä'


def test_extract_json_array_reads_named_array() -> None:
    text = 'prefix {"items":[{"a":1},{"a":2}]} suffix'
    assert discovery.extract_json_array(text, "items") == [{"a": 1}, {"a": 2}]
    assert discovery.extract_json_array(text, "missing") is None


def test_parse_product_cards_from_real_markup() -> None:
    products = discovery.parse_product_cards(
        LOCALE, _fixture("product_listing.html"), is_weekly_deal=True
    )
    assert len(products) == 3

    first = products[0]
    assert first.article_code is not None and first.article_code.isdigit()
    assert len(first.article_code) == 7
    assert first.title  # non-empty display title
    assert first.price == 21.77  # rendered as separate whole and fractional parts
    assert first.is_weekly_deal is True
    assert first.is_new is False
    assert first.url.startswith("https://www.action.com/de-de/p/")
    assert first.article_code in first.url

    # Every card yields a unique 7-digit article code.
    codes = {p.article_code for p in products}
    assert len(codes) == 3


def test_listing_without_product_objects_falls_back_to_rendered_cards() -> None:
    html = _fixture("product_listing.html")
    assert discovery.parse_listing_products(LOCALE, html) == discovery.parse_product_cards(LOCALE, html)


def test_parse_listing_products_reads_real_product_objects() -> None:
    products = discovery.parse_listing_products(
        LOCALE, _fixture("weekly_deals_flight.html"), is_weekly_deal=True
    )
    # Streaming order is kept; the repeated product and the "$..." reference are skipped.
    assert [item.article_code for item in products] == ["208008", "3206149", "3225776", "3220604"]

    springform = products[0]  # long-running article with a 6-digit number
    assert springform.title == "Zenker Springform"
    assert springform.url == "https://www.action.com/de-de/p/208008/zenker-springform/"
    assert (springform.price, springform.regular_price, springform.currency) == (3.99, 4.99, "EUR")
    assert springform.unit_price is None  # "3,99 €/st" only repeats the price
    assert (springform.description, springform.brand) == ("Ø 26 cm", "Zenker")
    assert springform.image_url == (
        "https://asset.action.com/image/upload/t_digital_product_image/w_640/28183420.webp"
    )
    assert springform.is_weekly_deal and springform.deal_week_scope == "current_week"

    glasses = products[1]
    assert glasses.unit_price == "1,00 €/st"
    assert glasses.description == "3 Stück | 210 ml"
    assert products[3].brand is None


def test_flight_products_reject_incomplete_or_foreign_data() -> None:
    html = _flight_page(
        _product("3206149", href="https://example.com/p/3206149/"),
        _product("12345"),  # not an article number
        _product("3225776", title="$undefined"),
        _product(
            "3220604",
            description="$undefined",
            price={"current": {"amount": 4.99}, "original": {"amount": 4.99}},
        ),
        _product("3230607", price={"current": {"amount": -1}}),
    )
    products = {item.article_code: item for item in discovery.parse_flight_products(LOCALE, html)}
    assert set(products) == {"3206149", "3220604", "3230607"}
    # A product link to another site is replaced by the official product URL.
    assert products["3206149"].url == "https://www.action.com/de-de/p/3206149/"
    assert products["3220604"].regular_price is None  # not cheaper than usual
    assert products["3220604"].description is None
    assert products["3220604"].currency == LOCALE.currency
    assert products["3230607"].price is None


def test_parse_next_page_url_only_follows_the_same_listing() -> None:
    page = "https://www.action.com/de-de/wochenangebote/"
    assert discovery.parse_next_page_url(_fixture("weekly_deals_flight.html"), page) == (
        "https://www.action.com/de-de/wochenangebote/?page=2"
    )
    assert discovery.parse_next_page_url(
        '<link rel="next" href="/de-de/wochenangebote/?page=3"/>', f"{page}?page=2"
    ) == f"{page}?page=3"
    for href in (
        "https://example.com/de-de/wochenangebote/?page=2",
        "https://www.action.com/de-de/neu/?page=2",
        "https://www.action.com/de-de/wochenangebote/?page=2&sort=price",
        "https://www.action.com/de-de/wochenangebote/?page=last",
    ):
        assert discovery.parse_next_page_url(f'<link rel="next" href="{href}"/>', page) is None
    assert discovery.parse_next_page_url(_fixture("product_listing.html"), page) is None


def test_card_image_url_requests_the_card_size() -> None:
    card = "https://asset.action.com/image/upload/t_digital_product_image/w_640/3225776_abc.webp"
    assert discovery.card_image_url("https://asset.action.com/image/upload/3225776_abc") == card
    assert discovery.card_image_url(card.replace("w_640", "w_1920")) == card
    assert discovery.card_image_url("https://asset.action.com/image/upload/3225776_abc.png") == card
    assert discovery.card_image_url("https://cdn.example.com/photo.jpg") == "https://cdn.example.com/photo.jpg"
    assert discovery.card_image_url(None) is None


def test_parse_recall_cards_from_real_markup() -> None:
    recalls = discovery.parse_recall_cards(LOCALE, _fixture("recalls.html"))
    assert len(recalls) == 2

    by_code = {r.article_code: r for r in recalls}
    assert "3212263" in by_code  # Blondspray recall
    assert "3225164" in by_code  # Cokoc recall

    blondspray = by_code["3212263"]
    assert blondspray.ean == "8715342048819"
    assert blondspray.pdf_url is not None
    assert blondspray.pdf_url.startswith("https://asset.action.com/")


def test_parse_store_coordinates_flags_closed_stores() -> None:
    stores = discovery.parse_store_coordinates(_fixture("store_locator.html"))
    assert len(stores) == 6

    active = [s for s in stores if not s.permanently_closed]
    closed = [s for s in stores if s.permanently_closed]
    assert len(active) == 5
    assert len(closed) == 1
    assert closed[0].store_id == "9999"

    sample = active[0]
    assert isinstance(sample.latitude, float)
    assert isinstance(sample.longitude, float)
    assert 35.0 < sample.latitude < 72.0  # within the European operating area


def test_parse_top_level_categories_reads_names_and_slugs() -> None:
    categories = discovery.parse_top_level_categories(LOCALE, _fixture("homepage_nav.html"))
    slugs = {c.slug: c.name for c in categories}
    assert slugs["wohnen"] == "Wohnen"
    assert slugs["essen--trinken"] == "Essen & Trinken"
    assert all(c.url.startswith("https://www.action.com/de-de/c/") for c in categories)


def test_discover_storefront_endpoints_generalized() -> None:
    endpoints = discovery.discover_storefront_endpoints(LOCALE, _fixture("homepage_nav.html"))
    assert endpoints.new_arrivals_url == "https://www.action.com/de-de/neu/"
    assert endpoints.weekly_deals_url == "https://www.action.com/de-de/wochenangebote/"
    assert endpoints.stores_url == "https://www.action.com/de-de/laden/"
    assert endpoints.recalls_url is not None and "produktinformation" in endpoints.recalls_url

    moment_slugs = {m.slug for m in endpoints.moments}
    assert {"weihnachten", "halloween"} <= moment_slugs
