"""Synthetic account API fixtures; no personal receipts or cookies."""
import asyncio
from unittest.mock import AsyncMock

import pytest

from custom_components.action_eu_discounter.infrastructure.receipt_api import ReceiptAPI, number, parse_detail, parse_summary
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
                {"description": "WiFi socket", "code": "1234567", "quantity": 2,
                 "price": {"adjustedSalesPrice": 2.49, "regularSalesPrice": 2.99}}]}}},
        ]
        api = ReceiptAPI(http)
        summaries = await api.summaries(LOCALE, 0)
        assert [s.receipt_id for s in summaries] == ["a", "b"]
        assert http.post_json.call_args_list[1].args[1]["variables"]["offset"] == "next"
        detail = await api.detail(LOCALE, summaries[0])
        assert len(filter_receipts_by_query([detail], "wifi")) == 1
        assert len(filter_receipts_by_query([detail], "1234567")) == 1
        assert detail.line_items[0].quantity == 2
        assert detail.line_items[0].unit_price == 2.49
    asyncio.run(run())


def test_receipt_prices_and_metadata_are_normalized():
    summary = parse_summary({
        "id": "meta",
        "dateTime": "2026-12-03T17:45:00",
        "store": {"id": "store-1", "name": "Offenbach", "address": {
            "street": "Frankfurter Straße", "houseNumber": "39-45",
            "postalCode": "63065", "city": "Offenbach am Main",
        }},
        "price": {"total": "21,22", "currency": "EUR"},
    })
    assert summary.purchase_time == "17:45"
    assert summary.store_street == "Frankfurter Straße 39-45"
    assert summary.store_postal_code == "63065"
    assert summary.store_city == "Offenbach am Main"
    detail = parse_detail(summary, {"id": "meta", "qrCode": "receipt-qr", "products": [
        {"description": "Milka Oreo", "code": "2558074", "quantity": 1,
         "price": {"salesPrice": "1,79"}},
    ]})
    assert detail.barcode == "receipt-qr"
    assert detail.line_items[0].unit_price == 1.79
    assert number("1.234,56") == 1234.56


def test_explicit_detail_qr_probe_is_best_effort():
    async def run():
        http = AsyncMock()
        http.post_json.side_effect = [
            {"data": {"receipt": {"id": "qr", "products": []}}},
            {"data": {"receipt": {"id": "qr", "qrCode": "scan-me"}}},
        ]
        summary = parse_summary(row("qr"))
        detail = await ReceiptAPI(http).detail(LOCALE, summary, include_qr=True)
        assert detail.barcode == "scan-me"
        assert http.post_json.await_count == 2
    asyncio.run(run())


def test_original_receipt_uses_the_action_com_page_and_strips_scripts():
    async def run():
        http = AsyncMock()
        http.get_authenticated_action_html.return_value = (
            "<!doctype html><html><head><title>Action receipt</title></head>"
            "<body><main>Original Action receipt</main>"
            "<script>window.stealAccountData()</script></body></html>"
        )
        summary = parse_summary(row("577_20261125164824_101_3454"))

        html = await ReceiptAPI(http).original_page(LOCALE, summary)

        http.get_authenticated_action_html.assert_awaited_once_with(
            "https://www.action.com/de-de/mein-action/meine-kassenbons/details/"
            "?receiptId=577_20261125164824_101_3454"
        )
        assert "Original Action receipt" in html
        assert '<base href="https://www.action.com/"' in html
        assert "stealAccountData" not in html

    asyncio.run(run())


def test_original_receipt_does_not_guess_unverified_storefront_routes():
    async def run():
        http = AsyncMock()
        summary = parse_summary(row("receipt-1"))
        with pytest.raises(ActionHttpError, match="route is not verified"):
            await ReceiptAPI(http).original_page(get_locale("fr-fr"), summary)
        http.get_authenticated_action_html.assert_not_awaited()

    asyncio.run(run())


def test_coordinator_reuses_the_receipt_index_while_search_batches_run():
    from types import SimpleNamespace

    homeassistant_core = pytest.importorskip("homeassistant.core")
    if not hasattr(homeassistant_core, "HomeAssistant"):
        pytest.skip("Full Home Assistant is not installed in this test environment")
    from custom_components.action_eu_discounter.coordinator import ActionDataUpdateCoordinator

    async def run():
        coordinator = object.__new__(ActionDataUpdateCoordinator)
        coordinator._ensure_oauth = AsyncMock()
        coordinator._receipt_summaries_cache = None
        coordinator._receipt_summaries_expires_at = 0
        coordinator._receipt_summaries_lock = asyncio.Lock()
        coordinator.config_entry = SimpleNamespace(data={"hreflang": "de-de"})
        summaries = [object(), object(), object()]

        async def fetch_summaries(*_args):
            await asyncio.sleep(0.01)
            return summaries

        coordinator._auth_gateway = SimpleNamespace(
            fetch_receipt_summaries=AsyncMock(side_effect=fetch_summaries)
        )

        results = await asyncio.gather(*(coordinator.async_list_receipts() for _ in range(5)))

        assert all(result == summaries for result in results)
        coordinator._auth_gateway.fetch_receipt_summaries.assert_awaited_once()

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


def test_blank_query_and_scan_diagnostics():
    from custom_components.action_eu_discounter.application.use_cases import SearchReceiptsUseCase
    from custom_components.action_eu_discounter.infrastructure.auth_gateway import ActionWebAuthGateway

    async def run():
        from custom_components.action_eu_discounter.infrastructure.http_client import ActionHttpClient
        http = AsyncMock(spec=ActionHttpClient)
        http.post_json.side_effect = [
            page(["a"]),  # Verify the configured account session.
            page(["a"]),
            {"data": {"receipt": {"id": "a", "products": [
                {"description": "USB C Cable", "code": "1234567", "quantity": 2},
                {"description": "Äpfel", "code": "7654321", "quantity": 1},
            ]}}},
            page([]),
        ]
        gateway = ActionWebAuthGateway(http)
        assert await gateway.authenticate(LOCALE, None, None, "example=fixture")
        use_case = SearchReceiptsUseCase(gateway, gateway)
        report = await use_case.execute_report(LOCALE, "  ")
        assert report.scanned_receipts == 1
        assert report.scanned_items == 2
        assert len(report.hits) == 1
        assert len(report.hits[0].matched_items) == 2
        empty = await use_case.execute_report(LOCALE, "USB")
        assert empty.scanned_receipts == empty.scanned_items == 0
        assert not empty.hits
    asyncio.run(run())
