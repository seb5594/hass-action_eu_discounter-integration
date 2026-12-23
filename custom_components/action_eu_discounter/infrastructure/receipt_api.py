"""Read-only receipt contract from the Action.com web client (November 2026)."""
from __future__ import annotations

import base64
import binascii
import re
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from ..domain.models import (
    DigitalReceiptDetail,
    DigitalReceiptLineItem,
    DigitalReceiptSummary,
    DigitalReceiptVat,
)
from .http_client import ActionHttpError, _graphql_error_summary

ACTION_WEB_CLIENT_VERSION = "1.353"

# ReceiptListItemStore is a reduced GraphQL type; address is only exposed by
# the full ReceiptDetails store type queried below.
LIST_QUERY = """query ReceiptList($limit: Int, $offset: String) {
  receiptList(limit: $limit, offset: $offset) {
    receipts { id dateTime dateTimeFormat store { name id } price { currency total } }
    hasNext offset
  }
}"""
DETAIL_QUERY = """query ReceiptDetails($receiptId: String!) {
  receipt(id: $receiptId) {
    id receiptNumber dateTimeFormat
    store { id name address }
    returningPeriod {
      totalDays daysLeft remainingDays returnable lastReturnDate lastReturnDateFormat
    }
    price {
      total subTotal employeeDiscount otherDiscounts currency
      format { total subTotal employeeDiscount otherDiscounts }
      vat {
        format {
          perPercentage {
            percentage
            specification { vatAmount totalIncludingVat totalExcludingVat }
          }
          total { vatAmount totalIncludingVat totalExcludingVat }
        }
      }
    }
    totalQuantity barcode qrCode dateTime barcodeBase64Svg
    products {
      code description totalPriceFormat quantity
      price { adjustedSalesPrice regularSalesPrice }
    }
    paymentMethods warrantyYears
    membershipId
  }
}"""
SEARCH_DETAIL_QUERY = """query ReceiptDetails($receiptId: String!) {
  receipt(id: $receiptId) {
    id products {
      code description totalPriceFormat quantity
      price { adjustedSalesPrice regularSalesPrice }
    }
  }
}"""
_QR_FIELDS = ("qrCode", "barcode", "barcodeValue", "returnQrCode")


def number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        # Action occasionally serializes prices with a locale decimal comma.  Do
        # not silently turn a thousands separator into a decimal separator: for
        # strings we normalize only the unambiguous forms.
        raw = str(value).strip().replace("\u00a0", "")
        if "," in raw and "." not in raw:
            raw = raw.replace(",", ".")
        elif "," in raw and "." in raw and raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        result = Decimal(raw)
        return float(result) if result.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def _text(value):
    return str(value).strip() if value is not None else ""


def _formatted_number(value):
    """Parse an Action.com localized price string without its currency symbol."""
    parsed = number(value)
    if parsed is not None:
        return parsed
    raw = _text(value).replace("−", "-")
    match = re.search(r"[-+]?[0-9][0-9.,\s\u00a0]*", raw)
    return number(re.sub(r"\s+", "", match.group(0))) if match else None


def _store_fields(store):
    """Read address fields when the receipt response includes them."""
    if not isinstance(store, dict):
        return {}
    raw_address = store.get("address")
    address = raw_address if isinstance(raw_address, dict) else {}
    street = _text(address.get("street") or address.get("streetName") or store.get("street"))
    house_number = _text(address.get("houseNumber") or address.get("house_number") or store.get("houseNumber"))
    if street and house_number and house_number not in street:
        street = f"{street} {house_number}"
    postal_code = _text(address.get("postalCode") or address.get("postal_code") or store.get("postalCode"))
    city = _text(address.get("city") or address.get("locality") or store.get("city"))
    formatted_address = _text(raw_address) if isinstance(raw_address, str) else ""
    if formatted_address:
        postal_match = re.search(
            r"(?<![A-Z0-9])(?:[A-Z]\d{2}\s?[A-Z0-9]{4}|"
            r"[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}|\d{4}\s?[A-Z]{2}|\d{3,6})"
            r"(?![A-Z0-9])",
            formatted_address,
            re.IGNORECASE,
        )
        if postal_match:
            street = street or formatted_address[:postal_match.start()].strip(" ,")
            postal_code = postal_code or postal_match.group(0).strip()
            locality = formatted_address[postal_match.end():].strip(" ,")
            city = city or locality.split(",", maxsplit=1)[0].strip()
    if not formatted_address:
        formatted_address = ", ".join(part for part in (
            street,
            " ".join(part for part in (postal_code, city) if part),
        ) if part)
    return {
        "store_id": _text(store.get("id")) or None,
        "store_street": street or None,
        "store_postal_code": postal_code or None,
        "store_city": city or None,
        "store_address": formatted_address or None,
    }


# Action.com prints the purchase moment in the shopper's language, for example
# "Mittwoch, 23. Dezember 2026 um 14:38". Every storefront language uses a 24-hour
# clock with a colon, while dates use dots, slashes or words.
_PRINTED_CLOCK_RE = re.compile(r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?(?![\d:])")


def printed_purchase_time(formatted) -> str | None:
    """Return the clock time printed in Action's localized purchase date, if any."""
    matches = _PRINTED_CLOCK_RE.findall(_text(formatted)) if formatted else []
    if not matches:
        return None
    hour, minute = matches[-1]
    return f"{int(hour):02d}:{minute}"


def _purchase_time(value, formatted=None):
    """Return the purchase time as printed on the receipt (store time).

    The printed ``dateTimeFormat`` comes first: the machine-readable ``dateTime`` does
    not reliably carry store time (a receipt printed at 14:38 in December came with
    13:38). Without a printed time, a timestamp with an offset is converted to the
    local time zone and one without an offset is taken as it is.
    """
    printed = printed_purchase_time(formatted)
    if printed or not value:
        return printed
    raw = _text(value)
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return raw[11:16] if len(raw) >= 16 and raw[10] in "T " else None
    if parsed.tzinfo is not None:
        parsed = _as_local_time(parsed)
    return parsed.strftime("%H:%M")


def _as_local_time(moment: datetime) -> datetime:
    """Convert to Home Assistant's time zone, or the system zone outside of it."""
    try:
        from homeassistant.util import dt as dt_util
    except ImportError:
        return moment.astimezone()
    return dt_util.as_local(moment)


def _barcode(obj):
    if not isinstance(obj, dict):
        return None
    for key in _QR_FIELDS:
        value = obj.get(key)
        if isinstance(value, dict):
            value = value.get("value") or value.get("data") or value.get("text")
        if value not in (None, ""):
            return str(value)
    return None


def _barcode_svg(obj):
    """Return Action.com's receipt barcode SVG as a safe data URI when available."""
    value = obj.get("barcodeBase64Svg") if isinstance(obj, dict) else None
    if not isinstance(value, str) or not value.strip():
        return None
    raw = value.strip()
    prefix = "data:image/svg+xml;base64,"
    encoded = raw[len(prefix):] if raw.startswith(prefix) else raw
    try:
        svg = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        if raw.lstrip().startswith("<svg") or raw.lstrip().startswith("<?xml"):
            svg = raw.encode("utf-8")
        else:
            return None
    if len(svg) > 256_000:
        return None
    markup = svg.decode("utf-8", errors="replace")
    if not re.search(r"<svg(?:\s|>)", markup, re.IGNORECASE):
        return None
    if re.search(
        r"<script\b|\bon[a-z]+\s*=|(?:href|src)\s*=\s*['\"](?:javascript:|https?:)",
        markup,
        re.IGNORECASE,
    ):
        return None
    safe = base64.b64encode(svg).decode("ascii")
    return f"data:image/svg+xml;base64,{safe}"


def parse_summary(obj):
    try:
        if not obj["id"]:
            raise ValueError
        purchase = date.fromisoformat(obj["dateTime"][:10])
        price = obj["price"] if isinstance(obj.get("price"), dict) else {}
        amount = number(price.get("total"))
        if amount is None:
            raise ValueError
        store = obj.get("store") if isinstance(obj.get("store"), dict) else {}
        return DigitalReceiptSummary(
            receipt_id=str(obj["id"]), purchase_date=purchase,
            weekday_label=purchase.strftime("%A"), store_name=str(store["name"]),
            total_amount=amount, currency=price.get("currency"),
            purchase_time=_purchase_time(obj.get("dateTime"), obj.get("dateTimeFormat")),
            date_time_format=_text(obj.get("dateTimeFormat")) or None,
            formatted_total_amount=_text(
                (price.get("format") if isinstance(price.get("format"), dict) else {}).get("total")
            ) or None,
            **_store_fields(store),
        )
    except (KeyError, ValueError, TypeError, AttributeError) as err:
        raise ActionHttpError("Invalid receipt summary returned by Action.com") from err


def parse_detail(summary, obj):
    if not isinstance(obj, dict) or str(obj.get("id")) != summary.receipt_id:
        raise ActionHttpError("Action.com receipt missing or ID mismatch")
    products = obj.get("products")
    if not isinstance(products, list):
        raise ActionHttpError("Action.com receipt has no product list")
    lines = []
    for item in products:
        if not isinstance(item, dict) or not item.get("description"):
            raise ActionHttpError("Invalid Action.com receipt product")
        price = item.get("price") if isinstance(item.get("price"), dict) else {}
        quantity = number(item.get("quantity"))
        # The API has no explicit EAN field; never fabricate one from an article code.
        # Keep Action.com's adjusted amount as the displayed item price, falling back to
        # the regular amount when no adjusted price is available. The API does not
        # expose a separate line total, so do not infer one from quantity.
        item_price = next((number(price.get(key)) for key in (
            "adjustedSalesPrice", "regularSalesPrice", "salesPrice", "unitPrice",
            "amount", "value", "total",
        ) if number(price.get(key)) is not None), None)
        regular_price = number(price.get("regularSalesPrice"))
        adjusted_price = number(price.get("adjustedSalesPrice"))
        total_price = _formatted_number(item.get("totalPriceFormat"))
        lines.append(DigitalReceiptLineItem(
            description=str(item["description"]),
            article_code=str(item["code"]) if item.get("code") is not None else None,
            quantity=quantity if quantity is not None else 1.0,
            unit_price=item_price,
            total_price=total_price,
            is_offer=(adjusted_price is not None and regular_price is not None
                      and adjusted_price < regular_price),
            formatted_total_price=_text(item.get("totalPriceFormat")) or None,
        ))
    detail_summary = summary
    if obj.get("dateTime") or isinstance(obj.get("store"), dict):
        store = obj.get("store") if isinstance(obj.get("store"), dict) else {}
        updates = _store_fields(store)
        if obj.get("dateTime") or obj.get("dateTimeFormat"):
            updates["purchase_time"] = _purchase_time(
                obj.get("dateTime"), obj.get("dateTimeFormat") or summary.date_time_format
            )
        if obj.get("dateTimeFormat"):
            updates["date_time_format"] = _text(obj.get("dateTimeFormat"))
        price = obj.get("price") if isinstance(obj.get("price"), dict) else {}
        price_format = price.get("format") if isinstance(price.get("format"), dict) else {}
        if price_format.get("total"):
            updates["formatted_total_amount"] = _text(price_format.get("total"))
        updates = {key: value for key, value in updates.items() if value}
        if updates:
            detail_summary = replace(summary, **updates)

    price = obj.get("price") if isinstance(obj.get("price"), dict) else {}
    price_format = price.get("format") if isinstance(price.get("format"), dict) else {}
    returning = obj.get("returningPeriod") if isinstance(obj.get("returningPeriod"), dict) else {}
    vat = price.get("vat") if isinstance(price.get("vat"), dict) else {}
    vat_format = vat.get("format") if isinstance(vat.get("format"), dict) else {}
    raw_rates = vat_format.get("perPercentage")
    if not isinstance(raw_rates, list):
        raw_rates = []
    vat_breakdown = []
    for rate in raw_rates:
        if not isinstance(rate, dict):
            continue
        specification = rate.get("specification") if isinstance(rate.get("specification"), dict) else {}
        vat_breakdown.append(DigitalReceiptVat(
            percentage=_text(rate.get("percentage")) or None,
            vat_amount=_formatted_number(specification.get("vatAmount")),
            total_including_vat=_formatted_number(specification.get("totalIncludingVat")),
            total_excluding_vat=_formatted_number(specification.get("totalExcludingVat")),
        ))
    raw_methods = obj.get("paymentMethods")
    if isinstance(raw_methods, str):
        raw_methods = [raw_methods]
    elif not isinstance(raw_methods, list):
        raw_methods = []
    remaining_days = returning.get("daysLeft")
    if remaining_days is None:
        remaining_days = returning.get("remainingDays")
    payment_methods = tuple(
        label for value in raw_methods
        if (label := _text(
            value.get("name") or value.get("label") or value.get("type")
            if isinstance(value, dict) else value
        ))
    )

    # QR payload names differ between Action.com contract revisions. The official
    # receipt query supplies qrCode and barcode; never derive a code from the ID.
    return DigitalReceiptDetail(
        summary=detail_summary,
        line_items=tuple(lines),
        barcode=_barcode(obj),
        qr_code=_text(obj.get("qrCode")) or None,
        barcode_svg=_barcode_svg(obj),
        receipt_number=_text(obj.get("receiptNumber")) or None,
        total_quantity=number(obj.get("totalQuantity")),
        subtotal_amount=_formatted_number(price.get("subTotal")) or _formatted_number(price_format.get("subTotal")),
        employee_discount_amount=_formatted_number(price.get("employeeDiscount")) or _formatted_number(price_format.get("employeeDiscount")),
        other_discount_amount=_formatted_number(price.get("otherDiscounts")) or _formatted_number(price_format.get("otherDiscounts")),
        vat_breakdown=tuple(vat_breakdown),
        payment_methods=payment_methods,
        membership_id=_text(obj.get("membershipCardMasked") or obj.get("membershipId")) or None,
        warranty_years=_formatted_number(obj.get("warrantyYears")),
        returnable=returning.get("returnable") if isinstance(returning.get("returnable"), bool) else None,
        return_days=int(number(returning.get("totalDays"))) if number(returning.get("totalDays")) is not None else None,
        return_days_left=int(number(remaining_days)) if number(remaining_days) is not None else None,
        last_return_date=_text(returning.get("lastReturnDateFormat") or returning.get("lastReturnDate")) or None,
    )


class ReceiptAPI:
    """Use the same read-only endpoint and cursor contract as the website."""

    def __init__(self, http):
        self.http = http

    async def query(self, locale, operation, document, variables):
        # Use the existing user-authorized Action.com web session only on the Action.com origin.
        language = f"{locale.language_code.lower()}-{locale.country_code.upper()}"
        result = await self.http.post_json(
            "https://www.action.com/api/graphql",
            {"operationName": operation, "query": document, "variables": variables,
             "extensions": {"headers": {"Accept-Language": language}}},
            headers={"Accept-Language": language, "apollographql-client-name": "web",
                     "x-client-version": ACTION_WEB_CLIENT_VERSION,
                     "x-apollo-operation-name": operation,
                     "Cache-Control": "no-cache"},
        )
        if result.get("errors") or not isinstance(result.get("data"), dict):
            raise ActionHttpError(
                "Action.com receipt API rejected the request",
                graphql_errors=tuple(_graphql_error_summary(result)),
            )
        return result["data"]

    async def summaries(self, locale, maximum=0, stop_on_ids=None):
        """Load newest-first summaries and optionally stop at a cached receipt."""
        stop_on_ids = stop_on_ids or set()
        output = []
        ids = set()
        seen = set()
        cursor = None
        while True:
            limit = min(14, maximum - len(output)) if maximum else 14
            variables = {"limit": limit}
            if cursor is not None:
                variables["offset"] = cursor
            data = await self.query(locale, "ReceiptList", LIST_QUERY, variables)
            page = data.get("receiptList")
            if not isinstance(page, dict) or not isinstance(page.get("receipts"), list):
                raise ActionHttpError("Invalid Action.com receipt list; re-authentication may be required")
            for item in page["receipts"]:
                summary = parse_summary(item)
                if summary.receipt_id in stop_on_ids:
                    return output
                if summary.receipt_id not in ids:
                    ids.add(summary.receipt_id)
                    output.append(summary)
                    if maximum and len(output) >= maximum:
                        return output
            if page.get("hasNext") is False:
                return output
            if page.get("hasNext") is not True:
                raise ActionHttpError("Action.com receipt pagination flag missing")
            cursor = page.get("offset")
            if not isinstance(cursor, str) or not cursor or cursor in seen:
                raise ActionHttpError("Action.com receipt pagination stopped at a repeated or missing cursor")
            seen.add(cursor)

    async def detail(self, locale, summary, include_qr=False):
        """Fetch one parsed Action.com receipt."""
        detail, _payload = await self.detail_record(locale, summary, include_qr)
        return detail

    async def detail_record(self, locale, summary, include_qr=True):
        """Fetch a parsed receipt and the receipt-only object returned by Action.com."""
        query = DETAIL_QUERY if include_qr else SEARCH_DETAIL_QUERY
        data = await self.query(locale, "ReceiptDetails", query,
                                {"receiptId": summary.receipt_id})
        payload = data.get("receipt")
        detail = parse_detail(summary, payload)
        # QR field names have changed between Action.com contract revisions.  Keep
        # the proven product query independent from this optional probe so an
        # unknown field can never break the receipt card.
        if include_qr and not detail.barcode:
            for field in _QR_FIELDS:
                query = f"""query ReceiptQrCode($receiptId: String!) {{
  receipt(id: $receiptId) {{ id {field} }}
}}"""
                try:
                    qr_data = await self.query(locale, "ReceiptQrCode", query,
                                               {"receiptId": summary.receipt_id})
                except ActionHttpError:
                    continue
                qr_receipt = qr_data.get("receipt")
                if isinstance(qr_receipt, dict) and str(qr_receipt.get("id")) == summary.receipt_id:
                    barcode = _barcode(qr_receipt)
                    if barcode:
                        detail = replace(detail, barcode=barcode)
                        payload = {**payload, **qr_receipt}
                        break
        if include_qr and not detail.membership_id:
            membership_query = """query ReceiptMembershipCard($receiptId: String!) {
  receipt(id: $receiptId) { id membershipId }
}"""
            try:
                member_data = await self.query(locale, "ReceiptMembershipCard", membership_query,
                                               {"receiptId": summary.receipt_id})
            except ActionHttpError:
                # Membership identifiers are optional in Action's GraphQL schema.
                # A provider-side schema change must not block opening the receipt.
                pass
            else:
                member_receipt = member_data.get("receipt")
                if isinstance(member_receipt, dict) and str(member_receipt.get("id")) == summary.receipt_id:
                    membership_id = _text(member_receipt.get("membershipId")) or None
                    if membership_id:
                        detail = replace(detail, membership_id=membership_id)
                        payload = {**payload, **member_receipt}
        return detail, payload
