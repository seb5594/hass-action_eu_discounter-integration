"""Listing pagination, leaflet merge and storefront search completion of the catalog gateway."""

from __future__ import annotations

import asyncio
import json
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

pytest.importorskip("homeassistant")

from custom_components.action_eu_discounter.domain.models import ProductItem
from custom_components.action_eu_discounter.infrastructure import catalog_gateway
from custom_components.action_eu_discounter.infrastructure.http_client import ActionHttpError
from custom_components.action_eu_discounter.infrastructure.locale_registry import get_locale

LOCALE = get_locale("de-de")
DEALS_URL = "https://www.action.com/de-de/wochenangebote/"
SEARCH_URL = "https://www.action.com/de-de/search/?q="
OFFER_PERIODS = {
    "current": {"week_id": "Promo2026Week52", "valid_from": "2026-12-23", "valid_to": "2026-12-29",
                "leaflet_url": "https://de.publications.action.com/week-52"},
    "next": {"week_id": "Promo2026Week53", "valid_from": "2026-12-30", "valid_to": "2027-01-05",
             "leaflet_url": "https://de.publications.action.com/week-53"},
}


def _product(code, price=2.99, regular=None, unit=None):
    return {
        "code": code,
        "href": f"https://www.action.com/de-de/p/{code}/artikel-{code}/",
        "title": f"Artikel {code}",
        "description": f"Beschreibung {code}",
        "image": f"https://asset.action.com/image/upload/{code}_photo",
        "price": {
            "currencyCode": "EUR",
            "current": {"amount": price, "formatted": f"{price:.2f} €".replace(".", ",")},
            "original": {"amount": regular} if regular else None,
            "unitInfo": {"formatted": unit} if unit else None,
        },
    }


def _page(*products, next_page=None):
    lines = "".join(
        f'{index:x}:["$","$L1f",null,{json.dumps({"product": product})}]\n'
        for index, product in enumerate(products, start=1)
    )
    link = f'<link rel="next" href="{DEALS_URL}?page={next_page}"/>' if next_page else ""
    return f"{link}<script>self.__next_f.push({json.dumps([1, lines])})</script>"


class FakeStorefront:
    """Answer known URLs; every other request fails like an unavailable page."""

    def __init__(self, pages):
        self.pages = pages
        self.requested = []

    async def get_text(self, url):
        self.requested.append(url)
        if url not in self.pages:
            raise ActionHttpError(f"no page for {url}", status=503)
        return self.pages[url]


def _gateway(pages, *, leaflet_items=(), offer_periods=None):
    http = FakeStorefront(pages)
    app = SimpleNamespace(offer_periods=AsyncMock(return_value=offer_periods or {}))
    gateway = catalog_gateway.ActionWebCatalogGateway(http, app_gateway=app)
    gateway._ensure_endpoints = AsyncMock(
        return_value=SimpleNamespace(weekly_deals_url=DEALS_URL, new_arrivals_url=None, preview_url=None)
    )
    by_scope = {}
    for item in leaflet_items:
        by_scope.setdefault(item.deal_week_scope, []).append(item)
    gateway._leaflets = SimpleNamespace(
        products=AsyncMock(side_effect=lambda locale, promotion, scope: list(by_scope.get(scope, [])))
    )
    return gateway, http


def _leaflet_item(code, scope, price, *, url=None, ean=None):
    period = OFFER_PERIODS["current" if scope == "current_week" else "next"]
    return ProductItem(
        f"Prospekt {code}",
        url or f"https://de.publications.action.com/week/product/{code}",
        article_code=code, ean=ean, price=price, currency="EUR",
        is_weekly_deal=True, deal_week_scope=scope,
        valid_from=date.fromisoformat(period["valid_from"]),
        valid_to=date.fromisoformat(period["valid_to"]),
    )


def test_listing_follows_every_page():
    async def run():
        gateway, http = _gateway({
            DEALS_URL: _page(_product("3000001"), _product("3000002"), next_page=2),
            f"{DEALS_URL}?page=2": _page(_product("3000003"), _product("3000001"), next_page=3),
            f"{DEALS_URL}?page=3": _page(_product("208008")),
        })
        items = await gateway._fetch_listing(LOCALE, DEALS_URL, is_weekly_deal=True)
        assert [item.article_code for item in items] == ["3000001", "3000002", "3000003", "208008"]
        assert len(http.requested) == 3

    asyncio.run(run())


def test_listing_stops_at_the_page_limit(monkeypatch):
    async def run():
        monkeypatch.setattr(catalog_gateway, "MAX_LISTING_PAGES", 3)
        pages = {DEALS_URL: _page(_product("3000001"), next_page=2)}
        for page in range(2, 10):
            pages[f"{DEALS_URL}?page={page}"] = _page(_product(f"300001{page}"), next_page=page + 1)
        gateway, http = _gateway(pages)
        items = await gateway._fetch_listing(LOCALE, DEALS_URL)
        assert len(items) == 3
        assert len(http.requested) == 3

    asyncio.run(run())


def test_listing_stops_when_a_page_links_back():
    async def run():
        gateway, http = _gateway({
            DEALS_URL: _page(_product("3000001"), next_page=2),
            f"{DEALS_URL}?page=2": _page(_product("3000002"), next_page=2),
        })
        items = await gateway._fetch_listing(LOCALE, DEALS_URL)
        assert [item.article_code for item in items] == ["3000001", "3000002"]
        assert len(http.requested) == 2

    asyncio.run(run())


def test_failed_follow_up_page_keeps_the_last_complete_list():
    async def run():
        first_page = _page(_product("3000001"), _product("3000002"), next_page=2)
        gateway, http = _gateway({
            DEALS_URL: first_page,
            f"{DEALS_URL}?page=2": _page(_product("3000003")),
        })
        complete = await gateway._fetch_listing(LOCALE, DEALS_URL)
        assert len(complete) == 3

        # Page 2 is temporarily unavailable: no product vanishes from the list.
        del http.pages[f"{DEALS_URL}?page=2"]
        assert await gateway._fetch_listing(LOCALE, DEALS_URL) == complete

        # After the weekly changeover the first page is new; the current part wins.
        http.pages[DEALS_URL] = _page(_product("3100001"), next_page=2)
        changed = await gateway._fetch_listing(LOCALE, DEALS_URL)
        assert [item.article_code for item in changed] == ["3100001"]

    asyncio.run(run())


def test_unavailable_first_page_is_an_error():
    async def run():
        gateway, _ = _gateway({})
        with pytest.raises(ActionHttpError):
            await gateway._fetch_listing(LOCALE, DEALS_URL)

    asyncio.run(run())


def test_leaflet_offers_are_merged_dated_and_completed_by_search():
    async def run():
        gateway, http = _gateway(
            {
                DEALS_URL: _page(_product("3000001", price=4.95, regular=5.95)),
                f"{SEARCH_URL}3000009+3000010": _page(
                    _product("3000009", price=8.95, regular=11.95, unit="17,90 €/kg"),
                    _product("3000010", price=3.99, unit="19,95 €/l"),
                ),
            },
            leaflet_items=(
                _leaflet_item("3000001", "current_week", 4.95, ean="8712879170242"),
                _leaflet_item("3000009", "current_week", 8.95),
                _leaflet_item("3000010", "next_week", 2.99),
            ),
            offer_periods=OFFER_PERIODS,
        )
        deals = {
            item.article_code: item
            for item in await gateway.fetch_weekly_deals(LOCALE, include_next_week=True)
        }
        assert set(deals) == {"3000001", "3000009", "3000010"}

        website = deals["3000001"]  # storefront data first, the leaflet adds the EAN
        assert (website.title, website.price, website.regular_price) == ("Artikel 3000001", 4.95, 5.95)
        assert website.ean == "8712879170242"
        assert (website.valid_from, website.valid_to) == (date(2026, 12, 23), date(2026, 12, 29))

        current = deals["3000009"]  # only in the leaflet, completed by the search
        assert current.image_url.endswith("/w_640/3000009_photo.webp")
        assert current.url == "https://www.action.com/de-de/p/3000009/artikel-3000009/"
        assert (current.description, current.regular_price, current.unit_price) == (
            "Beschreibung 3000009", 11.95, "17,90 €/kg"
        )

        upcoming = deals["3000010"]  # next week's price is lower than today's
        assert (upcoming.price, upcoming.regular_price) == (2.99, 3.99)
        assert upcoming.unit_price is None  # today's unit price does not fit the offer price
        assert upcoming.valid_from == date(2026, 12, 30)

        assert sum(url.startswith(SEARCH_URL) for url in http.requested) == 1
        await gateway.fetch_weekly_deals(LOCALE, include_next_week=True)
        assert sum(url.startswith(SEARCH_URL) for url in http.requested) == 1  # cached

    asyncio.run(run())


def test_unavailable_search_keeps_the_leaflet_offers():
    async def run():
        gateway, _ = _gateway(
            {DEALS_URL: _page()},
            leaflet_items=(_leaflet_item("3000009", "current_week", 8.95),),
            offer_periods=OFFER_PERIODS,
        )
        deals = await gateway.fetch_weekly_deals(LOCALE)
        assert [(item.article_code, item.image_url, item.price) for item in deals] == [
            ("3000009", None, 8.95)
        ]

    asyncio.run(run())


def test_image_refresh_asks_the_search_again():
    async def run():
        gateway, http = _gateway({f"{SEARCH_URL}3000009": _page()})
        missing = [_leaflet_item("3000009", "current_week", 8.95)]
        await gateway.enrich_missing_images(LOCALE, missing)
        http.pages[f"{SEARCH_URL}3000009"] = _page(_product("3000009", price=8.95))
        refreshed = await gateway.enrich_missing_images(LOCALE, missing)
        assert refreshed[0].image_url.endswith("/w_640/3000009_photo.webp")
        assert len(http.requested) == 2

    asyncio.run(run())
