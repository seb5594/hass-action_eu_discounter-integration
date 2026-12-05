"""Regression tests for the live-verified read-only app API."""
import asyncio
from unittest.mock import AsyncMock

import pytest

from custom_components.action_eu_discounter.domain.models import StoreLocation
from custom_components.action_eu_discounter.infrastructure.app_gateway import (
    ActionAppGateway, app_headers, enrich_app_store, parse_offer_periods,
)
from custom_components.action_eu_discounter.infrastructure.http_client import ActionHttpError
from custom_components.action_eu_discounter.infrastructure.locale_registry import get_locale

LOCALE = get_locale("de-de")


def marker():
    return StoreLocation("3778", "Store 3778", "", "", "", "DE", 50.15763, 8.63467,
                         LOCALE.base_url + "laden/")


def payload():
    # Representative contract fixture; not a captured personal or live response.
    return {"id": "3778", "name": "Example",
            "address": {"street": "Example street", "houseNumber": "8",
                        "houseNumberExtra": "A", "postalCode": "12345", "city": "Example"},
            "openingDays": [
                {"date": "2026-11-30", "closed": False,
                 "openingHour": {"openFrom": "09:00", "openUntil": "20:00"}},
                {"date": "2026-12-01", "closed": True},
            ]}


def test_store_merge():
    result = enrich_app_store(marker(), payload())
    assert result.street == "Example street 8A"
    assert result.postal_code == "12345"
    assert result.city == "Example"
    assert result.opening_hours == {"2026-11-30": "09:00–20:00", "2026-12-01": "closed"}
    assert result.details_source == "Action.com GraphQL"
    assert result.latitude == marker().latitude


def test_wrong_id_never_enriches():
    obj = payload()
    obj["id"] = "other"
    assert enrich_app_store(marker(), obj) == marker()


def test_store_api_requests_exact_id():
    async def run():
        http = AsyncMock()
        http.post_json.return_value = {"data": {"storeDetails": payload()}}
        result = await ActionAppGateway(http).store_details(LOCALE, marker())
        assert result.street
        args = http.post_json.call_args
        assert args.args[1]["variables"] == {"id": "3778"}
        assert args.kwargs["headers"]["Accept-Language"] == "de-DE"
        assert "Authorization" not in args.kwargs["headers"]
    asyncio.run(run())


def test_missing_data_is_failure():
    async def run():
        http = AsyncMock()
        http.post_json.return_value = {"errors": [{"message": "unavailable"}]}
        with pytest.raises(ActionHttpError):
            await ActionAppGateway(http).store_details(LOCALE, marker())
    asyncio.run(run())


def test_market_headers():
    assert app_headers(get_locale("nl-be"))["Accept-Language"] == "nl-BE"
    assert app_headers(LOCALE)["api-version"] == "1"


def test_offer_periods_and_login_gate():
    obj = {"next": {"promotion": {"name": "Promo2026Week49", "startDate": "2026-12-02",
                                  "endDate": "2026-12-08"},
                    "nextWeekdealsLogin": {"prompt": "Login"}, "leafletUrl": "https://example.org/"}}
    periods = parse_offer_periods(obj)
    assert periods["next"]["week_id"] == "Promo2026Week49"
    assert periods["next"]["login_required"] is True
    obj["next"]["promotion"]["endDate"] = "2026-12-09"
    assert parse_offer_periods(obj) == {}
