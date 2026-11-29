"""Read-only smoke probe for the Action Android 1.136.0 GraphQL contract.

No account, tokens, personal location or extracted API keys are used.
The app endpoint and operations were recovered from the original APK.
This probe deliberately does not treat login-gated previews as an API failure.
"""
from __future__ import annotations

import json
import urllib.request
import re
from urllib.parse import urlencode, urlsplit
from urllib.error import HTTPError, URLError

GATEWAY = "https://gateway.action.com/api/gateway"
HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Accept-Language": "de-DE",
    "api-version": "1",
    "x-client-type": "app",
    "x-client-app-type": "consumer",
    "x-client-os": "Android",
    "x-client-version": "1.136.0",
    "User-Agent": "HomeAssistant-ActionDiscounter/1.0",
}
STORE = """query GetStoreDetails($id: ID!) {
  storeDetails(id: $id) {
    id name address { street houseNumber houseNumberExtra postalCode city }
    openingDays { dayName date description closed openingHour { openFrom openUntil } }
    meta { permanentlyClosedDate }
  }
}"""
WEEKS = """query GetWeekdealsPage {
  cmsWeekdealsOverviewPage {
    current { ...WeekdealsTab }
    next { ...WeekdealsTab }
  }
}
fragment WeekdealsTab on CmsWeekdealsTab {
  title promotion { name label startDate endDate }
  leafletUrl nextWeekdealsLogin { prompt subtitle imageUrl }
  content {
    __typename
    ... on CmsWeekdealsProductsGridContent {
      weekdealsProductsGrid {
        title promotion { name label startDate endDate }
        query { searchTerm filters { promotions isNew categories subCategories subSubCategories categoryPaths } }
      }
    }
    ... on CmsWeekdealsProductCarouselContent {
      weekdealsProductCarousel {
        promotion { label startDate endDate }
        productSlider { products { ...ProductSummary } }
      }
    }
    ... on CmsWeekdealsWithLoyaltyCardCarouselContent {
      weekdealsWithLoyaltyCardCarousel {
        promotion { label startDate endDate }
        productSlider { products { ...ProductSummary } }
      }
    }
  }
}
fragment ProductSummary on Product {
  code title href category subCategory isDeal isNew image
  price { currencyCode current { amount } original { formattedWithCurrencyPosition } }
}"""
LEAFLETS = """query GetCmsLeafletUrls { cmsLeafletUrls { nextWeekdeals presents weekdeals } }"""


def request(operation, query, variables=None):
    body = json.dumps({"operationName": operation, "query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(GATEWAY, data=body, headers=HEADERS, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            result = json.loads(response.read())
            return {"http_status": response.status, **result}
    except HTTPError as err:
        # Do not publish potentially sensitive response bodies or headers.
        return {"http_status": err.code}
    except (URLError, TimeoutError, ValueError) as err:
        return {"error_type": type(err).__name__}


def summarize(response, field):
    data = response.get("data") or {}
    return {
        "http_status": response.get("http_status"),
        "error_type": response.get("error_type"),
        "graphql_errors": len(response.get("errors") or []),
        "field_present": isinstance(data, dict) and data.get(field) is not None,
    }


def run_probe():
    store = request("GetStoreDetails", STORE, {"id": "3778"})
    overview = request("GetWeekdealsPage", WEEKS)
    leaflet = request("GetCmsLeafletUrls", LEAFLETS)
    out = {
        "store": summarize(store, "storeDetails"),
        "weeks": summarize(overview, "cmsWeekdealsOverviewPage"),
        "leaflets": summarize(leaflet, "cmsLeafletUrls"),
    }
    obj = (store.get("data") or {}).get("storeDetails")
    if isinstance(obj, dict):
        address = obj.get("address") or {}
        out["store"].update({
            "id_matches": str(obj.get("id")) == "3778",
            "address_complete": all(address.get(key) for key in ("street", "houseNumber", "postalCode", "city")),
            "opening_days": len(obj.get("openingDays") or []),
        })
    obj = (overview.get("data") or {}).get("cmsWeekdealsOverviewPage")
    if isinstance(obj, dict):
        for key in ("current", "next"):
            tab = obj.get(key)
            if isinstance(tab, dict):
                content = tab.get("content") or []
                out["weeks"][key] = {
                    "promotion": tab.get("promotion"),
                    "login_prompt": bool(tab.get("nextWeekdealsLogin")),
                    "content_types": [item.get("__typename") for item in content if isinstance(item, dict)],
                    "has_leaflet": bool(tab.get("leafletUrl")),
                }
    obj = (leaflet.get("data") or {}).get("cmsLeafletUrls")
    if isinstance(obj, dict):
        out["leaflets"]["next_available"] = bool(obj.get("nextWeekdeals"))
    return out


def probe_oidc_metadata():
    """Check public issuer metadata only; do not attempt login or token exchange."""
    results = []
    for issuer in (
        "https://fidm.eu1.gigya.com/oidc/op/v1.0/4_biN1HflUZMQEQFsg9m60VA",
        "https://fidm.eu1.gigya.com/oidc/op/v1.0/4_vMxFLLzfMu6uQMqu8Ntqgg",
    ):
        try:
            with urllib.request.urlopen(issuer + "/.well-known/openid-configuration", timeout=12) as response:
                data = json.load(response)
            results.append({"metadata_available": True,
                "device_endpoint_advertised": bool(data.get("device_authorization_endpoint")),
                "grant_types": data.get("grant_types_supported", []),
                "pkce_methods": data.get("code_challenge_methods_supported", [])})
        except (HTTPError, URLError, TimeoutError, ValueError):
            results.append({"metadata_available": False})
    return results


def probe_public_leaflet():
    """Report the public viewer response shape, without publishing any account content."""
    try:
        result = request("GetWeekdealsPage", WEEKS)
        tab = result["data"]["cmsWeekdealsOverviewPage"]["next"]
        url = tab["leafletUrl"]
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname.endswith(".publications.action.com"):
            return {"available": False}
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "HomeAssistant-ActionDiscounter/1.0"}), timeout=15) as r:
            html = r.read().decode()
            final_url = r.geturl()
        match = re.search(r"\bvar\s+data\s*=\s*(\{)", html)
        obj, _ = json.JSONDecoder().raw_decode(html[match.start(1):])
        base = obj["config"]["canonicalUrl"].rstrip("/")
        if urlsplit(base).netloc != urlsplit(final_url).netloc:
            return {"available": False}
        params = urlencode({"version": obj["cacheToken"], "page": "1"})
        results = {"pages": obj["numPages"], "publication": obj["slug"], "spreads": {}}
        for spread in ("1", "4-5"):
            with urllib.request.urlopen(urllib.request.Request(
                    f"{base}/page/{spread}/hotspots_data.json?{params}",
                    headers={"User-Agent": "HomeAssistant-ActionDiscounter/1.0"}), timeout=15) as r:
                items = json.load(r)
                next_page = bool(r.headers.get("X-Next-Page"))
            products = [p for h in items if isinstance(h, dict) for p in (h.get("products") or [])
                        if isinstance(p, dict)]
            results["spreads"][spread] = {"hotspots": len(items), "products": len(products),
                "product_keys": sorted({k for p in products for k in p}), "next_page": next_page}
        return results
    except (HTTPError, URLError, TimeoutError, ValueError, TypeError, KeyError, AttributeError) as err:
        return {"available": False, "error_type": type(err).__name__}


if __name__ == "__main__":
    print(json.dumps(run_probe(), indent=2))
