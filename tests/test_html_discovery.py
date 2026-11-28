"""Unit tests for the language-agnostic storefront parsers.

Fixtures under ``tests/fixtures/`` are trimmed real responses captured from
``www.action.com/de-de`` so the parsers are verified against the actual markup.
"""

from __future__ import annotations

from pathlib import Path

from custom_components.action_eu_discounter.infrastructure import html_discovery as discovery
from custom_components.action_eu_discounter.infrastructure.locale_registry import get_locale

FIXTURES = Path(__file__).resolve().parent / "fixtures"
LOCALE = get_locale("de-de")


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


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
    assert first.is_weekly_deal is True
    assert first.is_new is False
    assert first.url.startswith("https://www.action.com/de-de/p/")
    assert first.article_code in first.url

    # Every card yields a unique 7-digit article code.
    codes = {p.article_code for p in products}
    assert len(codes) == 3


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
