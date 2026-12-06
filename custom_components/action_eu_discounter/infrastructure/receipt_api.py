"""Read-only receipt contract from the Action.com web client (November 2026)."""
from __future__ import annotations

from datetime import date, datetime
from dataclasses import replace
from decimal import Decimal, InvalidOperation
import re
from urllib.parse import quote

from ..domain.models import DigitalReceiptDetail, DigitalReceiptLineItem, DigitalReceiptSummary, DigitalReceiptVat
from .http_client import ActionHttpError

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
    paymentMethods membershipId warrantyYears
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
    address = store.get("address") if isinstance(store.get("address"), dict) else {}
    street = _text(address.get("street") or address.get("streetName") or store.get("street"))
    house_number = _text(address.get("houseNumber") or address.get("house_number") or store.get("houseNumber"))
    if street and house_number and house_number not in street:
        street = f"{street} {house_number}"
    return {
        "store_id": _text(store.get("id")) or None,
        "store_street": street or None,
        "store_postal_code": _text(address.get("postalCode") or address.get("postal_code") or store.get("postalCode")) or None,
        "store_city": _text(address.get("city") or address.get("locality") or store.get("city")) or None,
    }


def _purchase_time(value):
    """Return the server-provided local purchase time without inventing a timezone."""
    if not value:
        return None
    raw = _text(value)
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return raw[11:16] if len(raw) >= 16 and raw[10] in "T " else None
    return parsed.strftime("%H:%M")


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
            purchase_time=_purchase_time(obj.get("dateTime")),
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
        total_price = _formatted_number(item.get("totalPriceFormat"))
        lines.append(DigitalReceiptLineItem(
            description=str(item["description"]),
            article_code=str(item["code"]) if item.get("code") is not None else None,
            quantity=quantity if quantity is not None else 1.0,
            unit_price=item_price,
            total_price=total_price,
        ))
    detail_summary = summary
    if obj.get("dateTime") or isinstance(obj.get("store"), dict):
        store = obj.get("store") if isinstance(obj.get("store"), dict) else {}
        updates = _store_fields(store)
        if obj.get("dateTime"):
            updates["purchase_time"] = _purchase_time(obj.get("dateTime"))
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
        receipt_number=_text(obj.get("receiptNumber")) or None,
        total_quantity=number(obj.get("totalQuantity")),
        subtotal_amount=_formatted_number(price.get("subTotal")) or _formatted_number(price_format.get("subTotal")),
        employee_discount_amount=_formatted_number(price.get("employeeDiscount")) or _formatted_number(price_format.get("employeeDiscount")),
        other_discount_amount=_formatted_number(price.get("otherDiscounts")) or _formatted_number(price_format.get("otherDiscounts")),
        vat_breakdown=tuple(vat_breakdown),
        payment_methods=payment_methods,
        membership_id=_text(obj.get("membershipId")) or None,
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
                     "x-client-version": "1.347", "x-apollo-operation-name": operation,
                     "Cache-Control": "no-cache"},
        )
        if result.get("errors") or not isinstance(result.get("data"), dict):
            raise ActionHttpError("Action.com receipt API rejected the request; check the account session")
        return result["data"]

    async def summaries(self, locale, maximum=0):
        """Zero means all available receipts; stop only at the server's final cursor."""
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
        query = DETAIL_QUERY if include_qr else SEARCH_DETAIL_QUERY
        data = await self.query(locale, "ReceiptDetails", query,
                                {"receiptId": summary.receipt_id})
        detail = parse_detail(summary, data.get("receipt"))
        if not include_qr or detail.barcode:
            return detail

        # QR field names have changed between Action.com contract revisions.  Keep
        # the proven product query independent from this optional probe so an
        # unknown field can never break the receipt card.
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
                    return replace(detail, barcode=barcode)
        return detail

    def original_page_url(self, locale, summary):
        """Build Action.com's genuine receipt detail URL for verified German routes."""
        if not str(locale.hreflang).lower().startswith("de-"):
            raise ActionHttpError(
                f"The original receipt page route is not verified for {locale.hreflang}"
            )
        receipt_id = str(summary.receipt_id)
        if not receipt_id or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for char in receipt_id):
            raise ActionHttpError("Invalid Action.com receipt ID")
        url = (
            "https://www.action.com/"
            f"{locale.hreflang.lower()}/mein-action/meine-kassenbons/details/"
            f"?receiptId={quote(receipt_id, safe='')}"
        )
        return url
