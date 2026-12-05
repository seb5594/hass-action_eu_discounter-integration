"""Read-only Action.com app GraphQL client, verified against Android 1.136.0.

No credentials or private API keys are required for the public store queries.
The service is undocumented, so a failed request never replaces valid fallback data.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import Any

from ..domain.models import LocaleInfo, StoreLocation
from .http_client import ActionHttpClient, ActionHttpError

GATEWAY = "https://gateway.action.com/api/gateway"
APP_VERSION = "1.136.0"
STORE_QUERY = """query GetStoreDetails($id: ID!) {
  storeDetails(id: $id) {
    id name
    address { street houseNumber houseNumberExtra postalCode city }
    meta { initialOpeningDate initialOpeningDay permanentlyClosedDate }
    openingDays { dayName date description closed openingHour { openFrom openUntil } }
  }
}"""
WEEKS_QUERY = """query GetWeekdealsPage {
  cmsWeekdealsOverviewPage {
    current { ...WeekdealsTab }
    next { ...WeekdealsTab }
  }
}
fragment WeekdealsTab on CmsWeekdealsTab {
  title promotion { name label startDate endDate }
  leafletUrl nextWeekdealsLogin { prompt subtitle imageUrl }
}"""


def app_headers(locale: LocaleInfo) -> dict[str, str]:
    """Use the market language tag and API version observed in the app interceptor."""
    return {
        "Accept-Language": locale.hreflang.split("-")[0] + "-" + locale.country_code,
        "api-version": "1",
        "x-client-type": "app",
        "x-client-app-type": "consumer",
        "x-client-os": "Android",
        "x-client-version": APP_VERSION,
        "User-Agent": "HomeAssistant-ActionDiscounter/1.0",
    }


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def enrich_app_store(store: StoreLocation, obj: Any) -> StoreLocation:
    """Merge official store details only when the numeric ID matches."""
    if not isinstance(obj, dict) or _text(obj.get("id")) != store.store_id:
        return store
    address = obj.get("address")
    if not isinstance(address, dict):
        address = {}
    number = _text(address.get("houseNumber")) + _text(address.get("houseNumberExtra"))
    street = " ".join(filter(None, (_text(address.get("street")), number)))
    hours = {}
    for day in obj.get("openingDays") or []:
        if not isinstance(day, dict):
            continue
        key = _text(day.get("date")) or _text(day.get("dayName"))
        if not key:
            continue
        if day.get("closed") is True:
            hours[key] = "closed"
            continue
        intervals = day.get("openingHour") or []
        if isinstance(intervals, dict):
            intervals = [intervals]
        spans = [
            f"{interval['openFrom']}–{interval['openUntil']}"
            for interval in intervals
            if isinstance(interval, dict) and interval.get("openFrom") and interval.get("openUntil")
        ]
        if spans:
            hours[key] = ", ".join(spans)
    return replace(
        store,
        name=_text(obj.get("name")) or store.name,
        street=street or store.street,
        postal_code=_text(address.get("postalCode")) or store.postal_code,
        city=_text(address.get("city")) or store.city,
        opening_hours=hours or store.opening_hours,
        details_source="Action.com GraphQL",
    )


def parse_offer_periods(obj: Any) -> dict[str, dict[str, Any]]:
    """Expose only real server-provided dates and whether a login is requested."""
    result = {}
    if not isinstance(obj, dict):
        return result
    for key in ("current", "next"):
        tab = obj.get(key)
        if not isinstance(tab, dict):
            continue
        promo = tab.get("promotion")
        if not isinstance(promo, dict):
            continue
        try:
            start = date.fromisoformat(promo["startDate"][:10])
            end = date.fromisoformat(promo["endDate"][:10])
        except (KeyError, TypeError, ValueError):
            continue
        if (end - start).days != 6:
            continue
        result[key] = {
            "week_id": promo.get("name"),
            "valid_from": start.isoformat(),
            "valid_to": end.isoformat(),
            "label": promo.get("label"),
            "login_required": bool(tab.get("nextWeekdealsLogin")),
            "leaflet_url": tab.get("leafletUrl"),
        }
    return result


class ActionAppGateway:
    """Public GraphQL operations over an anonymous transport."""

    def __init__(self, http: ActionHttpClient) -> None:
        self._http = http

    async def query(self, locale, operation, document, variables=None):
        response = await self._http.post_json(
            GATEWAY,
            {"operationName": operation, "query": document, "variables": variables or {}},
            headers=app_headers(locale),
        )
        data = response.get("data")
        if not isinstance(data, dict):
            raise ActionHttpError(f"GraphQL returned no data for {operation}")
        return data

    async def store_details(self, locale, store):
        obj = await self.store_details_by_id(locale, store.store_id)
        return enrich_app_store(store, obj)

    async def store_details_by_id(self, locale, store_id: str) -> dict:
        """Return the verified public store object for receipt address enrichment."""
        data = await self.query(locale, "GetStoreDetails", STORE_QUERY, {"id": store_id})
        obj = data.get("storeDetails")
        if not isinstance(obj, dict) or _text(obj.get("id")) != str(store_id):
            raise ActionHttpError("GraphQL store ID missing or does not match")
        return obj

    async def offer_periods(self, locale):
        data = await self.query(locale, "GetWeekdealsPage", WEEKS_QUERY)
        return parse_offer_periods(data.get("cmsWeekdealsOverviewPage"))
