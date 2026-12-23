"""Synthetic account API fixtures; no personal receipts or cookies."""
import asyncio
from datetime import date, timedelta, timezone
from unittest.mock import AsyncMock

import pytest

from custom_components.action_eu_discounter.domain.services import filter_receipts_by_query
from custom_components.action_eu_discounter.infrastructure.http_client import ActionHttpError
from custom_components.action_eu_discounter.infrastructure.locale_registry import get_locale
from custom_components.action_eu_discounter.infrastructure.receipt_api import (
    LIST_QUERY,
    ReceiptAPI,
    number,
    parse_detail,
    parse_summary,
    printed_purchase_time,
)
from custom_components.action_eu_discounter.infrastructure.receipt_urls import receipt_detail_url

LOCALE = get_locale("de-de")


def test_receipt_list_query_uses_the_reduced_store_type():
    assert "store { name id }" in LIST_QUERY
    assert "store { name id address }" not in LIST_QUERY


def test_official_receipt_url_targets_the_selected_receipt():
    assert receipt_detail_url(
        LOCALE, "701_20261203174509_101_3517"
    ) == (
        "https://www.action.com/de-de/mein-action/meine-kassenbons/details/"
        "?receiptId=701_20261203174509_101_3517"
    )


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
        list_query = http.post_json.call_args_list[0].args[1]["query"]
        assert "store { name id }" in list_query
        assert "address" not in list_query
        assert http.post_json.call_args_list[1].args[1]["variables"]["offset"] == "next"
        detail = await api.detail(LOCALE, summaries[0])
        search_query = http.post_json.call_args_list[2].args[1]["query"]
        assert "totalPriceFormat" in search_query
        assert "qrCode" not in search_query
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
    detail = parse_detail(summary, {
        "id": "meta", "receiptNumber": "701", "totalQuantity": 4,
        "qrCode": "receipt-qr", "paymentMethods": ["Karte"], "warrantyYears": 2,
        "price": {
            "subTotal": "18,22 €",
            "vat": {"format": {"perPercentage": [{"percentage": 19, "specification": {
                "vatAmount": "2,39 €", "totalIncludingVat": "14,95 €",
                "totalExcludingVat": "12,56 €",
            }}]}},
        },
        "returningPeriod": {"totalDays": 7, "daysLeft": 3, "returnable": True,
                            "lastReturnDateFormat": "11. Dezember 2026"},
        "products": [{"description": "Milka Oreo", "code": "2558074", "quantity": 1,
                      "totalPriceFormat": "1,79 €", "price": {"salesPrice": "1,79"}}],
    })
    assert detail.barcode == "receipt-qr"
    assert detail.receipt_number == "701"
    assert detail.total_quantity == 4
    assert detail.subtotal_amount == 18.22
    assert detail.vat_breakdown[0].total_excluding_vat == 12.56
    assert detail.vat_breakdown[0].total_including_vat == 14.95
    assert detail.payment_methods == ("Karte",)
    assert detail.return_days_left == 3
    assert detail.last_return_date == "11. Dezember 2026"
    assert detail.warranty_years == 2
    assert detail.line_items[0].unit_price == 1.79
    assert detail.line_items[0].total_price == 1.79
    assert number("1.234,56") == 1234.56


def test_original_receipt_format_fields_and_offer_prices_are_preserved():
    summary = parse_summary({
        "id": "original-format",
        "dateTime": "2026-12-03T19:45:00",
        "dateTimeFormat": "Donnerstag, 3. Dezember 2026 um 19:45",
        "store": {"id": "store-1", "name": "Offenbach",
                  "address": "Odenwaldring 70,63069 OFFENBACH,DEUTSCHLAND"},
        "price": {"total": -14.95, "currency": "EUR",
                  "format": {"total": "-14,95 €"}},
    })
    detail = parse_detail(summary, {
        "id": "original-format",
        "dateTimeFormat": "Donnerstag, 3. Dezember 2026 um 19:45",
        "store": {"id": "store-1", "name": "Offenbach",
                  "address": "Odenwaldring 70,63069 OFFENBACH,DEUTSCHLAND"},
        "totalQuantity": -1,
        "price": {"total": -14.95, "currency": "EUR",
                  "format": {"total": "-14,95 €"}},
        "products": [{"description": "Kinderuhr mit GPS", "code": "3218068",
                      "quantity": -1, "totalPriceFormat": "-14,95 €",
                      "price": {"adjustedSalesPrice": 14.95, "regularSalesPrice": 19.95}}],
    })
    assert detail.summary.store_address == "Odenwaldring 70,63069 OFFENBACH,DEUTSCHLAND"
    assert detail.summary.store_street == "Odenwaldring 70"
    assert detail.summary.store_postal_code == "63069"
    assert detail.summary.store_city == "OFFENBACH"
    assert detail.summary.date_time_format == "Donnerstag, 3. Dezember 2026 um 19:45"
    assert detail.summary.formatted_total_amount == "-14,95 €"
    assert detail.line_items[0].formatted_total_price == "-14,95 €"
    assert detail.line_items[0].is_offer is True


def test_explicit_detail_qr_probe_is_best_effort():
    async def run():
        http = AsyncMock()
        http.post_json.side_effect = [
            {"data": {"receipt": {"id": "qr", "products": []}}},
            {"data": {"receipt": {"id": "qr", "qrCode": "scan-me"}}},
            {"errors": [{"message": "Field membershipId is not available"}]},
        ]
        summary = parse_summary(row("qr"))
        detail = await ReceiptAPI(http).detail(LOCALE, summary, include_qr=True)
        full_query = http.post_json.call_args_list[0].args[1]["query"]
        request_headers = http.post_json.call_args_list[0].kwargs["headers"]
        assert all(field in full_query for field in ("receiptNumber", "barcodeBase64Svg", "qrCode", "totalPriceFormat", "paymentMethods", "membershipId", "warrantyYears"))
        assert request_headers["x-client-version"] == "1.353"
        assert request_headers["x-apollo-operation-name"] == "ReceiptDetails"
        assert detail.barcode == "scan-me"
        assert http.post_json.await_count == 3
    asyncio.run(run())


def test_session_schema_error_is_not_misreported_as_an_expired_cookie():
    from custom_components.action_eu_discounter.infrastructure.auth_gateway import (
        ActionWebAuthGateway,
    )
    from custom_components.action_eu_discounter.infrastructure.http_client import (
        ActionHttpClient,
    )

    async def run():
        http = AsyncMock(spec=ActionHttpClient)
        http.post_json.side_effect = ActionHttpError(
            "Action.com rejected the receipt query",
            status=400,
            graphql_errors=(
                'GRAPHQL_VALIDATION_FAILED: Cannot query field "address" '
                'on type "ReceiptListItemStore".',
            ),
        )
        gateway = ActionWebAuthGateway(http)

        with pytest.raises(ActionHttpError, match="rejected the receipt query"):
            await gateway.authenticate(LOCALE, None, None, "example=fixture")

        assert gateway.is_authenticated is False

    asyncio.run(run())


def test_explicit_auth_rejection_still_marks_the_session_invalid():
    from custom_components.action_eu_discounter.infrastructure.auth_gateway import (
        ActionWebAuthGateway,
    )
    from custom_components.action_eu_discounter.infrastructure.http_client import (
        ActionHttpClient,
    )

    async def run():
        http = AsyncMock(spec=ActionHttpClient)
        http.post_json.side_effect = ActionHttpError("Unauthorized", status=401)
        gateway = ActionWebAuthGateway(http)

        assert not await gateway.authenticate(LOCALE, None, None, "example=fixture")

    asyncio.run(run())


def test_optional_membership_card_probe_does_not_break_receipt_data():
    async def run():
        summary = parse_summary(row("member"))
        http = AsyncMock()
        http.post_json.side_effect = [
            {"data": {"receipt": {"id": "member", "barcode": "qr", "products": []}}},
            {"data": {"receipt": {"id": "member", "membershipId": "1234567895924"}}},
        ]
        detail, payload = await ReceiptAPI(http).detail_record(LOCALE, summary, include_qr=True)
        assert detail.membership_id == "1234567895924"
        assert payload["membershipId"] == "1234567895924"
        assert "membershipId" in http.post_json.call_args_list[1].args[1]["query"]

    asyncio.run(run())


def test_original_receipt_svg_is_retained_and_unsafe_svg_is_rejected():
    import base64

    from custom_components.action_eu_discounter.infrastructure.receipt_api import _barcode_svg

    svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><path d="M0 0h1v1H0z"/></svg>'
    encoded = base64.b64encode(svg).decode("ascii")
    payload = {
        "id": "svg-receipt",
        "products": [],
        "barcode": "001354542511261010005773291648",
        "barcodeBase64Svg": encoded,
    }
    detail = parse_detail(parse_summary(row("svg-receipt")), payload)
    assert detail.barcode_svg == "data:image/svg+xml;base64," + encoded
    assert detail.qr_code is None
    qr_detail = parse_detail(
        parse_summary(row("svg-with-qr")),
        {**payload, "id": "svg-with-qr", "qrCode": "official-qr-payload"},
    )
    assert qr_detail.qr_code == "official-qr-payload"
    assert _barcode_svg({"barcodeBase64Svg": encoded}) == (
        "data:image/svg+xml;base64," + encoded
    )
    unsafe = base64.b64encode(b'<svg onload="alert(1)"></svg>').decode("ascii")
    assert _barcode_svg({"barcodeBase64Svg": unsafe}) is None


def test_coordinator_refreshes_legacy_archive_once_for_masked_member_card():
    from types import SimpleNamespace

    homeassistant_core = pytest.importorskip("homeassistant.core")
    if not hasattr(homeassistant_core, "HomeAssistant"):
        pytest.skip("Full Home Assistant is not installed in this test environment")
    from custom_components.action_eu_discounter.coordinator import ActionDataUpdateCoordinator

    async def run():
        summary = parse_summary(row("legacy-member"))
        old_payload = {"id": summary.receipt_id, "barcode": "qr", "products": []}
        new_payload = {**old_payload, "membershipCardMasked": "********5924"}
        refreshed_detail = parse_detail(summary, new_payload)
        coordinator = object.__new__(ActionDataUpdateCoordinator)
        coordinator._ensure_oauth = AsyncMock()
        coordinator._receipt_archive_ready = True
        coordinator._receipt_archive = SimpleNamespace(
            async_get_payload=AsyncMock(side_effect=[old_payload, new_payload]),
            async_save=AsyncMock(),
        )
        coordinator._receipt_membership_checked = set()
        coordinator._auth_gateway = SimpleNamespace(
            is_authenticated=True,
            fetch_receipt_record=AsyncMock(return_value=(refreshed_detail, new_payload)),
        )
        coordinator.config_entry = SimpleNamespace(data={"hreflang": "de-de"})

        first = await coordinator.async_get_receipt(summary, include_qr=True)
        second = await coordinator.async_get_receipt(summary, include_qr=True)

        assert first.membership_id == "********5924"
        assert second.membership_id == "********5924"
        coordinator._auth_gateway.fetch_receipt_record.assert_awaited_once()
        coordinator._receipt_archive.async_save.assert_awaited_once()

    asyncio.run(run())


def test_summary_sync_stops_at_first_fully_archived_receipt():
    async def run():
        http = AsyncMock()
        http.post_json.return_value = page(["new", "known", "older"], True, "next")
        summaries = await ReceiptAPI(http).summaries(
            LOCALE, 0, stop_on_ids={"known"}
        )
        assert [summary.receipt_id for summary in summaries] == ["new"]
        http.post_json.assert_awaited_once()

    asyncio.run(run())


def test_receipt_search_can_archive_each_official_record_as_it_scans():
    from custom_components.action_eu_discounter.application.use_cases import (
        SearchReceiptsUseCase,
    )

    async def run():
        summary = parse_summary(row("receipt-1"))
        payload = {
            "id": "receipt-1",
            "products": [
                {"description": "WiFi adapter", "code": "1234567", "quantity": 1}
            ],
        }
        detail = parse_detail(summary, payload)

        class Gateway:
            is_authenticated = True

            async def fetch_receipt_summaries(self, **_kwargs):
                return [summary]

            async def fetch_receipt_record(self, *_args, **_kwargs):
                return detail, payload

        archived = []

        async def archive(summary, receipt):
            archived.append((summary.receipt_id, receipt))

        report = await SearchReceiptsUseCase(Gateway(), Gateway()).execute_report(
            LOCALE, "wifi", on_receipt=archive
        )

        assert report.scanned_receipts == 1
        assert len(report.hits) == 1
        assert archived == [("receipt-1", payload)]

    asyncio.run(run())


def test_detail_record_returns_only_the_action_receipt_object():
    async def run():
        http = AsyncMock()
        payload = {
            "id": "receipt-1",
            "receiptNumber": "577",
            "qrCode": "scan-me",
            "products": [{"description": "Kinderuhr", "code": "3218068", "quantity": 1}],
        }
        http.post_json.return_value = {"data": {"receipt": payload}}
        summary = parse_summary(row("receipt-1"))

        detail, original_receipt = await ReceiptAPI(http).detail_record(
            LOCALE, summary, include_qr=True
        )

        assert detail.barcode == "scan-me"
        assert original_receipt == payload
        assert "html" not in original_receipt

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
        coordinator._receipt_archive_ready = True
        coordinator._receipt_archive = SimpleNamespace(
            async_summaries=AsyncMock(return_value=[]),
            async_receipt_ids=AsyncMock(return_value=set()),
        )
        coordinator.config_entry = SimpleNamespace(data={"hreflang": "de-de"})
        summaries = [
            SimpleNamespace(
                receipt_id=f"receipt-{index}", purchase_date=date(2026, 12, 1)
            )
            for index in range(3)
        ]

        async def fetch_summaries(*_args, **_kwargs):
            await asyncio.sleep(0.01)
            return summaries

        coordinator._auth_gateway = SimpleNamespace(
            is_authenticated=True,
            fetch_receipt_summaries=AsyncMock(side_effect=fetch_summaries)
        )

        results = await asyncio.gather(*(coordinator.async_list_receipts() for _ in range(5)))

        assert all(
            {item.receipt_id for item in result}
            == {item.receipt_id for item in summaries}
            for result in results
        )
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
    from custom_components.action_eu_discounter.infrastructure.auth_gateway import (
        ActionWebAuthGateway,
    )

    async def run():
        from custom_components.action_eu_discounter.infrastructure.http_client import (
            ActionHttpClient,
        )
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


def test_list_shows_the_purchase_time_printed_on_the_receipt():
    # Seen live: the raw timestamp was an hour behind the time Action printed.
    summary = parse_summary({
        "id": "utc-stamp",
        "dateTime": "2026-12-23T13:38:00Z",
        "dateTimeFormat": "Mittwoch, 23. Dezember 2026 um 14:38",
        "store": {"name": "Offenbach am Main"},
        "price": {"total": 12.43, "currency": "EUR"},
    })
    assert summary.purchase_time == "14:38"
    assert summary.purchase_date == date(2026, 12, 23)


@pytest.mark.parametrize(("printed", "expected"), [
    ("woensdag 23 december 2026 om 9:05", "09:05"),
    ("mercredi 23 décembre 2026 à 14:38", "14:38"),
    ("23.12.2026 14:38:59", "14:38"),
    ("23. Dezember 2026", None),
    (None, None),
])
def test_printed_purchase_time_reads_every_storefront_language(printed, expected):
    assert printed_purchase_time(printed) == expected


def test_timestamp_with_offset_is_shown_in_local_time(monkeypatch):
    from custom_components.action_eu_discounter.infrastructure import receipt_api

    monkeypatch.setattr(
        receipt_api, "_as_local_time",
        lambda moment: moment.astimezone(timezone(timedelta(hours=1))),
    )
    summary = parse_summary({
        "id": "offset-only", "dateTime": "2026-12-23T13:38:00Z",
        "store": {"name": "Offenbach"}, "price": {"total": 1, "currency": "EUR"},
    })
    assert summary.purchase_time == "14:38"

