"""Synthetic account API fixtures; no personal receipts or cookies."""
import asyncio
from unittest.mock import AsyncMock

import pytest

from custom_components.action_eu_discounter.infrastructure.receipt_api import ReceiptAPI
from custom_components.action_eu_discounter.infrastructure.http_client import ActionHttpError
from custom_components.action_eu_discounter.infrastructure.locale_registry import get_locale
from custom_components.action_eu_discounter.domain.services import filter_receipts_by_query

LOCALE = get_locale("de-de")


def row(receipt_id):
    return {"id": receipt_id, "dateTime": "2026-11-01T12:30:00",
            "store": {"name": "Example"}, "price": {"total": 12.50, "currency": "EUR"}}


def page(ids, more=False, cursor=None):
    return {"data": {"receiptList": {"receipts": [row(i) for i in ids],
                                     "hasNext": more, "offset": cursor}}}


def test_cursor_and_product_search():
    async def run():
        http = AsyncMock()
        http.post_json.side_effect = [
            page(["a"], True, "next"), page(["a", "b"]),
            {"data": {"receipt": {"id": "a", "products": [
                {"description": "WiFi socket", "code": "1234567", "quantity": 2}]}}},
        ]
        api = ReceiptAPI(http)
        summaries = await api.summaries(LOCALE, 0)
        assert [s.receipt_id for s in summaries] == ["a", "b"]
        assert http.post_json.call_args_list[1].args[1]["variables"]["offset"] == "next"
        detail = await api.detail(LOCALE, summaries[0])
        assert len(filter_receipts_by_query([detail], "wifi")) == 1
        assert len(filter_receipts_by_query([detail], "1234567")) == 1
        assert detail.line_items[0].quantity == 2
    asyncio.run(run())


@pytest.mark.parametrize("response", [{"errors": [{"message": "Denied"}]},
                                    {"data": {"receiptList": None}},
                                    page([], True, None)])
def test_failure_is_not_zero_matches(response):
    async def run():
        http = AsyncMock()
        http.post_json.return_value = response
        with pytest.raises(ActionHttpError):
            await ReceiptAPI(http).summaries(LOCALE, 0)
    asyncio.run(run())


def test_repeated_cursor_fails():
    async def run():
        http = AsyncMock()
        http.post_json.side_effect = [page(["a"], True, "x"), page(["b"], True, "x")]
        with pytest.raises(ActionHttpError):
            await ReceiptAPI(http).summaries(LOCALE, 0)
    asyncio.run(run())
