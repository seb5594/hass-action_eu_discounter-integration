"""Service registration for Action Discounter (receipt search and manual refresh)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError

from .const import (
    ATTR_MAX_RECEIPTS,
    ATTR_QUERY,
    DOMAIN,
    SERVICE_RECEIPT_SEARCH,
    SERVICE_REFRESH_DATA,
)
from .coordinator import ActionDataUpdateCoordinator

RECEIPT_SEARCH_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_QUERY): vol.All(str, vol.Length(min=1)),
        vol.Optional(ATTR_MAX_RECEIPTS, default=50): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=250)
        ),
    }
)


def async_register_services(hass: HomeAssistant) -> None:
    """Register domain services if not already registered."""
    if hass.services.has_service(DOMAIN, SERVICE_RECEIPT_SEARCH):
        return

    async def handle_receipt_search(call: ServiceCall) -> dict[str, Any]:
        """Search digital receipts by keyword or article code and return receipt dates."""
        query: str = call.data[ATTR_QUERY]
        max_receipts: int = call.data[ATTR_MAX_RECEIPTS]

        entries = hass.config_entries.async_entries(DOMAIN)
        if not entries:
            raise HomeAssistantError("No Action Discounter config entry is loaded.")

        coordinator: ActionDataUpdateCoordinator = entries[0].runtime_data
        try:
            hits = await coordinator.async_search_receipts(
                query=query,
                max_receipts=max_receipts,
            )
        except PermissionError as err:
            raise HomeAssistantError(str(err)) from err

        return {
            "query": query,
            "match_count": len(hits),
            "receipt_dates": [hit.purchase_date.isoformat() for hit in hits],
            "matches": [
                {
                    "receipt_id": hit.receipt_id,
                    "purchase_date": hit.purchase_date.isoformat(),
                    "weekday": hit.weekday_label,
                    "store_name": hit.store_name,
                    "total_amount": hit.total_amount,
                    "matched_items": [
                        {
                            "description": item.description,
                            "article_code": item.article_code,
                            "ean": item.ean,
                            "quantity": item.quantity,
                            "total_price": item.total_price,
                        }
                        for item in hit.matched_items
                    ],
                }
                for hit in hits
            ],
        }

    async def handle_refresh_data(call: ServiceCall) -> None:
        """Force an immediate refresh on all loaded coordinators."""
        for entry in hass.config_entries.async_entries(DOMAIN):
            coordinator: ActionDataUpdateCoordinator = entry.runtime_data
            await coordinator.async_request_refresh()

    hass.services.async_register(
        DOMAIN,
        SERVICE_RECEIPT_SEARCH,
        handle_receipt_search,
        schema=RECEIPT_SEARCH_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REFRESH_DATA,
        handle_refresh_data,
    )
