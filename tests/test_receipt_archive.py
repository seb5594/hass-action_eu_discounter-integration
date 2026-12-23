"""Tests for the per-entry SQLite archive of individual Action.com receipts."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, date, datetime, timedelta
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("homeassistant")

from custom_components.action_eu_discounter.domain.models import DigitalReceiptSummary
from custom_components.action_eu_discounter.infrastructure.receipt_archive import (
    ReceiptArchive,
    _decode_receipt,
    _retention_cutoff,
    summary_from_record,
    summary_to_record,
)


class _Hass:
    def __init__(self, base: Path) -> None:
        self.config = SimpleNamespace(path=lambda *parts: str(base.joinpath(*parts)))

    async def async_add_executor_job(self, target, *args):
        return await asyncio.get_running_loop().run_in_executor(
            None, partial(target, *args)
        )


def _summary(receipt_id: str, purchase_date: date) -> DigitalReceiptSummary:
    return DigitalReceiptSummary(
        receipt_id=receipt_id,
        purchase_date=purchase_date,
        weekday_label=purchase_date.strftime("%A"),
        store_name="Offenbach",
        total_amount=31.75,
        currency="EUR",
        store_street="Musterstraße 3",
        store_postal_code="63065",
        store_city="Offenbach",
        store_address="Musterstraße 3, 63065 Offenbach, DEUTSCHLAND",
        purchase_time="16:48",
        date_time_format="Mittwoch, 25. November 2026 um 16:48",
        formatted_total_amount="31,75 €",
    )


def test_archive_round_trips_only_the_individual_receipt(tmp_path):
    async def run():
        archive = ReceiptArchive(_Hass(tmp_path), "entry-one")
        await archive.async_initialize()
        summary = _summary("receipt-1", date(2026, 11, 25))
        original_action_receipt = {
            "id": "receipt-1",
            "receiptNumber": "577",
            "qrCode": "001354...",
            "membershipId": "1234567895924",
            "account": {"email": "must-not-be-saved@example.invalid"},
            "pageHtml": "<html>site shell</html>",
            "products": [
                {"code": "3218068", "description": "Kinderuhr", "quantity": 1}
            ],
        }

        await archive.async_save(summary, original_action_receipt)

        assert await archive.async_receipt_ids() == {"receipt-1"}
        archived = await archive.async_get_payload("receipt-1")
        assert archived == {
            "id": "receipt-1",
            "receiptNumber": "577",
            "qrCode": "001354...",
            "membershipCardMasked": "*********5924",
            "products": original_action_receipt["products"],
        }
        stored_summaries = await archive.async_summaries()
        assert stored_summaries == [summary]
        # Only Action's per-receipt object is stored; the page shell and page
        # URL are intentionally absent from the archive.
        assert "pageHtml" not in archived
        assert "account" not in archived
        assert "membershipId" not in archived
        assert archived["membershipCardMasked"] == "*********5924"
        assert stored_summaries[0].detail_url == ""
        assert Path(archive.path).exists()

    asyncio.run(run())


def test_receipt_payload_uses_light_compression_and_reads_legacy_json(tmp_path):
    async def run(tmp_path):
        receipt = {
            "id": "577_20261125164824_101_3454",
            "store": {
                "name": "Egelsbach",
                "address": "Kurt-Schumacher-Ring 3, 63329 Egelsbach",
            },
            "products": [
                {
                    "code": str(3218000 + index),
                    "description": "Kinderuhr mit GPS verbesserte Funktion",
                    "quantity": 1,
                    "totalPriceFormat": "14,95 €",
                }
                for index in range(20)
            ],
            "qrCode": "001354542511261010005773291648",
        }
        archive = ReceiptArchive(_Hass(tmp_path), "entry-compressed")
        await archive.async_initialize()
        await archive.async_save(
            _summary(receipt["id"], date(2026, 11, 25)), receipt
        )
        with archive._connection() as connection:
            stored = connection.execute(
                "SELECT action_receipt_json FROM receipts WHERE receipt_id = ?",
                (receipt["id"],),
            ).fetchone()[0]
        assert stored.startswith("zlib1:")
        assert len(stored) < len(json.dumps(receipt, ensure_ascii=False))
        assert await archive.async_get_payload(receipt["id"]) == receipt

        # Rows created before schema version 2 were stored as plain JSON.
        assert _decode_receipt(json.dumps(receipt)) == receipt

    asyncio.run(run(tmp_path))


def test_archive_prunes_receipts_older_than_two_years(tmp_path):
    async def run():
        archive = ReceiptArchive(_Hass(tmp_path), "entry-two")
        await archive.async_initialize()
        today = datetime.now(UTC).date()
        cutoff = _retention_cutoff(today)
        old_date = cutoff - timedelta(days=1)
        current_date = cutoff
        await archive.async_save(
            _summary("old", old_date), {"id": "old", "products": []}
        )
        await archive.async_save(
            _summary("kept", current_date), {"id": "kept", "products": []}
        )

        # Old details are discarded as soon as they are saved, not merely on reboot.
        assert await archive.async_prune() == 0
        assert await archive.async_receipt_ids() == {"kept"}
        assert await archive.async_get_payload("old") is None

    asyncio.run(run())


def test_archive_isolated_per_config_entry_and_removable(tmp_path):
    async def run():
        hass = _Hass(tmp_path)
        first = ReceiptArchive(hass, "entry-a")
        second = ReceiptArchive(hass, "entry-b")
        await first.async_initialize()
        await second.async_initialize()
        await first.async_save(
            _summary("receipt-a", date(2026, 12, 1)),
            {"id": "receipt-a", "products": []},
        )

        assert await first.async_receipt_ids() == {"receipt-a"}
        assert await second.async_receipt_ids() == set()
        await first.async_delete()
        assert not Path(first.path).exists()
        assert Path(second.path).exists()

    asyncio.run(run())


def test_archive_rejects_mismatched_receipt_id(tmp_path):
    async def run():
        archive = ReceiptArchive(_Hass(tmp_path), "entry-three")
        await archive.async_initialize()
        with pytest.raises(ValueError, match="does not match"):
            await archive.async_save(
                _summary("expected", date(2026, 12, 1)),
                {"id": "different", "products": []},
            )
        assert await archive.async_receipt_ids() == set()

    asyncio.run(run())


def test_archived_receipts_show_the_printed_purchase_time():
    record = summary_to_record(_summary("stored", date(2026, 12, 23)))
    record.update(purchase_time="13:38", date_time_format="Mittwoch, 23. Dezember 2026 um 14:38")
    assert summary_from_record(record).purchase_time == "14:38"

    record.update(date_time_format=None)
    assert summary_from_record(record).purchase_time == "13:38"

