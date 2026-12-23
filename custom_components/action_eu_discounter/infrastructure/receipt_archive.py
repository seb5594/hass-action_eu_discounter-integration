"""Private SQLite archive for individual Action.com receipt records."""

from __future__ import annotations

import base64
import json
import sqlite3
import zlib
from contextlib import contextmanager
from datetime import UTC, date, datetime
from pathlib import Path
from collections.abc import Iterator
from typing import Any

from homeassistant.core import HomeAssistant

from ..const import DOMAIN
from ..domain.models import DigitalReceiptSummary
from .receipt_api import printed_purchase_time

SCHEMA_VERSION = 2
RETENTION_YEARS = 2
_COMPRESSED_PREFIX = "zlib1:"
RECEIPT_FIELDS = frozenset(
    {
        "id",
        "receiptNumber",
        "dateTime",
        "dateTimeFormat",
        "store",
        "returningPeriod",
        "price",
        "totalQuantity",
        "barcode",
        "qrCode",
        "barcodeBase64Svg",
        "products",
        "paymentMethods",
        "warrantyYears",
        "membershipCardMasked",
    }
)


def _json_default(value: Any) -> str:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise TypeError(f"Unsupported receipt value: {type(value).__name__}")


def _encode_receipt(value: dict[str, Any]) -> str:
    """Store the official receipt JSON compressed when that actually saves space."""
    compact = json.dumps(
        value, ensure_ascii=False, default=_json_default, separators=(",", ":")
    )
    compressed = base64.urlsafe_b64encode(
        zlib.compress(compact.encode("utf-8"), level=1)
    ).decode("ascii")
    packed = _COMPRESSED_PREFIX + compressed
    return packed if len(packed) < len(compact) else compact


def _decode_receipt(value: str) -> dict[str, Any] | None:
    """Read both legacy plain JSON and the compact representation."""
    if value.startswith(_COMPRESSED_PREFIX):
        encoded = value[len(_COMPRESSED_PREFIX):]
        raw = zlib.decompress(base64.urlsafe_b64decode(encoded.encode("ascii")))
        value = raw.decode("utf-8")
    decoded = json.loads(value)
    return decoded if isinstance(decoded, dict) else None


def summary_to_record(summary: DigitalReceiptSummary) -> dict[str, Any]:
    """Convert one summary into JSON-safe fields without any website shell data."""
    return {
        "receipt_id": summary.receipt_id,
        "purchase_date": summary.purchase_date.isoformat(),
        "weekday_label": summary.weekday_label,
        "store_name": summary.store_name,
        "total_amount": summary.total_amount,
        "currency": summary.currency,
        "store_id": summary.store_id,
        "purchase_time": summary.purchase_time,
        "store_street": summary.store_street,
        "store_postal_code": summary.store_postal_code,
        "store_city": summary.store_city,
        "store_address": summary.store_address,
        "date_time_format": summary.date_time_format,
        "formatted_total_amount": summary.formatted_total_amount,
    }


def summary_from_record(record: dict[str, Any]) -> DigitalReceiptSummary:
    """Restore a receipt summary stored in SQLite."""
    return DigitalReceiptSummary(
        receipt_id=str(record["receipt_id"]),
        purchase_date=date.fromisoformat(str(record["purchase_date"])),
        weekday_label=str(record["weekday_label"]),
        store_name=str(record["store_name"]),
        total_amount=float(record["total_amount"]),
        currency=record.get("currency"),
        # A link to the full Action.com page is neither needed to search nor
        # part of the archived receipt itself.
        detail_url="",
        store_id=record.get("store_id"),
        # Older versions stored the time from the raw timestamp; the printed one wins.
        purchase_time=printed_purchase_time(record.get("date_time_format"))
        or record.get("purchase_time"),
        store_street=record.get("store_street"),
        store_postal_code=record.get("store_postal_code"),
        store_city=record.get("store_city"),
        store_address=record.get("store_address"),
        date_time_format=record.get("date_time_format"),
        formatted_total_amount=record.get("formatted_total_amount"),
    )


def _retention_cutoff(today: date) -> date:
    try:
        return today.replace(year=today.year - RETENTION_YEARS)
    except ValueError:
        # A February 29 receipt remains in the archive through February 28.
        return today.replace(year=today.year - RETENTION_YEARS, day=28)


class ReceiptArchive:
    """Store only receipt summaries and their original Action.com detail payloads."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._hass = hass
        self._entry_id = entry_id
        self.path = hass.config.path(
            ".storage", f"{DOMAIN}_receipts_{entry_id}.sqlite3"
        )

    async def async_initialize(self) -> None:
        """Create the per-entry database and apply retention cleanup."""
        await self._hass.async_add_executor_job(self._initialize)
        await self.async_prune()

    def _connect(self) -> sqlite3.Connection:
        path = Path(self.path)
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS receipts (
                    receipt_id TEXT PRIMARY KEY,
                    purchase_date TEXT NOT NULL,
                    summary_json TEXT NOT NULL,
                    action_receipt_json TEXT NOT NULL,
                    captured_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_receipts_purchase_date "
                "ON receipts(purchase_date DESC)"
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS archive_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )"""
            )
            connection.execute(
                "INSERT OR REPLACE INTO archive_meta(key, value) VALUES('schema_version', ?)",
                (str(SCHEMA_VERSION),),
            )

    async def async_receipt_ids(self) -> set[str]:
        """Return IDs of fully archived receipts, excluding summary-only records."""
        return await self._hass.async_add_executor_job(self._receipt_ids)

    def _receipt_ids(self) -> set[str]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT receipt_id FROM receipts WHERE action_receipt_json != ''"
            ).fetchall()
        return {str(row["receipt_id"]) for row in rows}

    async def async_summaries(self) -> list[DigitalReceiptSummary]:
        """Read summaries for every receipt still within the retention window."""
        records = await self._hass.async_add_executor_job(self._summary_records)
        return [summary_from_record(record) for record in records]

    def _summary_records(self) -> list[dict[str, Any]]:
        cutoff = _retention_cutoff(datetime.now(UTC).date()).isoformat()
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT summary_json FROM receipts WHERE purchase_date >= ? "
                "ORDER BY purchase_date DESC, receipt_id DESC",
                (cutoff,),
            ).fetchall()
        return [json.loads(row["summary_json"]) for row in rows]

    async def async_get_payload(self, receipt_id: str) -> dict[str, Any] | None:
        """Return the official per-receipt GraphQL object, never page-level HTML."""
        return await self._hass.async_add_executor_job(self._get_payload, receipt_id)

    def _get_payload(self, receipt_id: str) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT action_receipt_json FROM receipts WHERE receipt_id = ?",
                (receipt_id,),
            ).fetchone()
        if row is None:
            return None
        return _decode_receipt(row["action_receipt_json"])

    async def async_save(
        self,
        summary: DigitalReceiptSummary,
        action_receipt: dict[str, Any],
    ) -> None:
        """Atomically save one complete receipt object and its searchable summary."""
        await self._hass.async_add_executor_job(
            self._save,
            summary_to_record(summary),
            action_receipt,
        )

    def _save(self, summary: dict[str, Any], action_receipt: dict[str, Any]) -> None:
        receipt_id = str(summary["receipt_id"])
        if str(action_receipt.get("id")) != receipt_id:
            raise ValueError("Receipt payload ID does not match its summary")
        # Only persist fields belonging to Action.com's receipt contract. This
        # keeps page metadata, account data, and any unexpected API extensions
        # out of the archive.
        receipt_record = {
            key: value for key, value in action_receipt.items()
            if key in RECEIPT_FIELDS and key != "membershipCardMasked"
        }
        membership_id = str(action_receipt.get("membershipId") or
                            action_receipt.get("membershipCardMasked") or "").strip()
        if membership_id:
            compact_id = "".join(membership_id.split())
            receipt_record["membershipCardMasked"] = (
                compact_id if "*" in compact_id else "*" * max(0, len(compact_id) - 4) + compact_id[-4:]
            )
        captured_at = datetime.now(UTC).isoformat()
        with self._connection() as connection:
            connection.execute(
                """INSERT INTO receipts(
                    receipt_id, purchase_date, summary_json,
                    action_receipt_json, captured_at
                ) VALUES(?, ?, ?, ?, ?)
                ON CONFLICT(receipt_id) DO UPDATE SET
                    purchase_date=excluded.purchase_date,
                    summary_json=excluded.summary_json,
                    action_receipt_json=excluded.action_receipt_json,
                    captured_at=excluded.captured_at""",
                (
                    receipt_id,
                    summary["purchase_date"],
                    json.dumps(summary, ensure_ascii=False, separators=(",", ":")),
                    _encode_receipt(receipt_record),
                    captured_at,
                ),
            )
            cutoff = _retention_cutoff(datetime.now(UTC).date()).isoformat()
            connection.execute(
                "DELETE FROM receipts WHERE purchase_date < ?", (cutoff,)
            )

    async def async_prune(self) -> int:
        """Delete only individual receipt records older than the two-year window."""
        cutoff = _retention_cutoff(datetime.now(UTC).date()).isoformat()
        return await self._hass.async_add_executor_job(self._prune, cutoff)

    def _prune(self, cutoff: str) -> int:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM receipts WHERE purchase_date < ?", (cutoff,)
            )
            return int(cursor.rowcount)

    async def async_delete(self) -> None:
        """Remove this entry's receipt-only database and SQLite sidecars."""
        await self._hass.async_add_executor_job(self._delete)

    def _delete(self) -> None:
        path = Path(self.path)
        for candidate in (path, Path(f"{path}-wal"), Path(f"{path}-shm")):
            candidate.unlink(missing_ok=True)
