"""Public viewer contract fixtures derived from the provided HTML, not personal data."""
import asyncio
import json
from unittest.mock import AsyncMock

import pytest

from custom_components.action_eu_discounter.infrastructure.leaflet_gateway import (
    LeafletGateway, publication_metadata, spread_paths, product_from_hotspot,
)
from custom_components.action_eu_discounter.infrastructure.http_client import ActionHttpError
from custom_components.action_eu_discounter.infrastructure.locale_registry import get_locale

LOCALE = get_locale("de-de")
BASE = "https://de-pia.publications.action.com/action-pia-week-49-2026"
PROMO = {"week_id": "Promo2026Week49", "valid_from": "2026-12-02",
         "valid_to": "2026-12-08", "leaflet_url": BASE + "/page/1"}


def bootstrap(pages=36, token="abc"):
    return "var data = " + json.dumps({"slug": BASE.rsplit("/", 1)[-1], "numPages": pages,
                                      "cacheToken": token, "config": {"canonicalUrl": BASE + "/",
                                      "layout": "booklet"}}) + ";"


def test_booklet_page_count():
    assert len(spread_paths(36, "booklet")) == 19
    assert spread_paths(36, "booklet")[:3] == ["1", "2-3", "4-5"]
    assert spread_paths(36, "booklet")[-1] == "36"
    assert publication_metadata(bootstrap(), BASE, PROMO)[1] == 36


def test_reject_wrong_week():
    with pytest.raises(ActionHttpError):
        publication_metadata(bootstrap(), BASE, {**PROMO, "week_id": "Promo2026Week50"})


def test_internal_id_is_not_article_code():
    obj = {"id": 1234567, "title": "Test", "price": "2.99"}
    item = product_from_hotspot(LOCALE, obj, BASE, PROMO, "next_week")
    assert item.article_code is None
    assert item.price == 2.99
    assert item.deal_week_scope == "next_week"


def test_six_digit_article_code_is_kept():
    obj = {"id": 77, "title": "Zenker Kuchenform", "price": "4.99", "webshopIdentifier": "208008",
           "webshopUrl": "https://www.action.com/de-de/p/208008/zenker-kuchenform/"}
    item = product_from_hotspot(LOCALE, obj, BASE, PROMO, "current_week")
    assert item.article_code == "208008"
    assert item.url == "https://www.action.com/de-de/p/208008/zenker-kuchenform/"


def test_read_all_pages_and_resolve_stub():
    async def run():
        http = AsyncMock()
        token = {"value": "abc"}
        def response(url):
            if "/spreads.json?" in url:
                return "[]", url, None
            if "/product/123.json" in url:
                return json.dumps({"id": 123, "title": "Example", "webshopIdentifier": "1234567"}), url, None
            if "hotspots_data" in url:
                return json.dumps([{"type": "product", "products": [{"id": 123, "stub": True}]}]), url, None
            return bootstrap(4, token["value"]), BASE + "/page/1", None
        http.get_public_page.side_effect = response
        gateway = LeafletGateway(http)
        items = await gateway.products(LOCALE, PROMO, "next_week")
        assert len(items) == 1
        assert items[0].article_code == "1234567"
        assert any("/page/4/hotspots_data" in c.args[0] for c in http.get_public_page.call_args_list)

        # An unchanged publication costs one request for the viewer page only.
        before = http.get_public_page.await_count
        assert await gateway.products(LOCALE, PROMO, "next_week") == items
        assert http.get_public_page.await_count == before + 1

        # A republished leaflet carries a new version token and is read again.
        token["value"] = "def"
        before = http.get_public_page.await_count
        assert await gateway.products(LOCALE, PROMO, "next_week") == items
        assert http.get_public_page.await_count > before + 1
    asyncio.run(run())
