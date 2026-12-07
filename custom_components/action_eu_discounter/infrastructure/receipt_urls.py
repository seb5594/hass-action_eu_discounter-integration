"""Official Action.com receipt page URLs."""

from __future__ import annotations

from urllib.parse import quote


def receipt_detail_url(locale, receipt_id: str) -> str:
    """Build the official Action.com page URL for exactly one receipt."""
    receipt_path = "mein-action/meine-kassenbons/details/"
    return (
        f"{locale.base_url.rstrip('/')}/{receipt_path}"
        f"?receiptId={quote(str(receipt_id), safe='')}"
    )
