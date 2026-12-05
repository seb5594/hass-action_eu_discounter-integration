"""Read-only receipt contract from the Action.com web client (November 2026)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from ..domain.models import DigitalReceiptDetail, DigitalReceiptLineItem, DigitalReceiptSummary
from .http_client import ActionHttpError

LIST_QUERY = """query ReceiptList($limit: Int, $offset: String) {
  receiptList(limit: $limit, offset: $offset) {
    receipts { id dateTime dateTimeFormat store { name id } price { currency total } }
    hasNext offset
  }
}"""
DETAIL_QUERY = """query ReceiptDetails($receiptId: String!) {
  receipt(id: $receiptId) {
    id products { code description quantity price { adjustedSalesPrice regularSalesPrice } }
  }
}"""


def number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        result = Decimal(str(value))
        return float(result) if result.is_finite() else None
    except (InvalidOperation, ValueError):
        return None


def parse_summary(obj):
    try:
        if not obj["id"]:
            raise ValueError
        purchase = date.fromisoformat(obj["dateTime"][:10])
        amount = number(obj["price"]["total"])
        if amount is None:
            raise ValueError
        return DigitalReceiptSummary(
            receipt_id=str(obj["id"]), purchase_date=purchase,
            weekday_label=purchase.strftime("%A"), store_name=str(obj["store"]["name"]),
            total_amount=amount, currency=obj["price"].get("currency"),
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
        price = item.get("price") or {}
        quantity = number(item.get("quantity"))
        # The API has no explicit EAN field; never fabricate one from an article code.
        # Keep Action.com's adjusted amount as the displayed item price, falling back to
        # the regular amount when no adjusted price is available. The API does not
        # expose a separate line total, so do not infer one from quantity.
        item_price = number(price.get("adjustedSalesPrice"))
        if item_price is None:
            item_price = number(price.get("regularSalesPrice"))
        lines.append(DigitalReceiptLineItem(
            description=str(item["description"]),
            article_code=str(item["code"]) if item.get("code") is not None else None,
            quantity=quantity if quantity is not None else 1.0,
            unit_price=item_price,
        ))
    return DigitalReceiptDetail(summary=summary, line_items=tuple(lines))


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

    async def detail(self, locale, summary):
        data = await self.query(locale, "ReceiptDetails", DETAIL_QUERY,
                                {"receiptId": summary.receipt_id})
        return parse_detail(summary, data.get("receipt"))
