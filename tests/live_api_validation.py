"""Live API validation script.

Not part of the regular pytest suite - it reaches out to real ``www.action.com`` and is
meant to run on a schedule (see ``.github/workflows/api_validation.yml``). It verifies
that the parsing assumptions still hold against today's live markup and writes the result
to ``.github/api_status.json`` so a Shields endpoint badge can display the last successful
run in the README.

Exit code: 0 on success, 1 on any assertion failure. The ``api_status.json`` payload is
always written (success or failure), so the README badge always reflects the latest run.

Run locally with::

    python3 -I tests/live_api_validation.py
"""

from __future__ import annotations

import json
import os
import sys
import time
import types
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError

REPO_ROOT = Path(__file__).resolve().parent.parent
STATUS_PATH = REPO_ROOT / ".github" / "api_status.json"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)
LOCALE_HREFLANG = "de-de"
TARGETS = {
    "homepage": f"https://www.action.com/{LOCALE_HREFLANG}/",
    "weekly_deals": f"https://www.action.com/{LOCALE_HREFLANG}/wochenangebote/",
    "new_arrivals": f"https://www.action.com/{LOCALE_HREFLANG}/neu/",
    "recalls": f"https://www.action.com/{LOCALE_HREFLANG}/kundendienstseite/wichtige-produktinformation/",
    "stores": f"https://www.action.com/{LOCALE_HREFLANG}/laden/",
}


def _load_parser_module() -> tuple[object, object]:
    """Import the aiohttp-free parser modules without triggering the HA package __init__."""
    for name, rel in (
        ("custom_components", "custom_components"),
        (
            "custom_components.action_eu_discounter",
            "custom_components/action_eu_discounter",
        ),
        (
            "custom_components.action_eu_discounter.domain",
            "custom_components/action_eu_discounter/domain",
        ),
        (
            "custom_components.action_eu_discounter.infrastructure",
            "custom_components/action_eu_discounter/infrastructure",
        ),
    ):
        if name not in sys.modules:
            stub = types.ModuleType(name)
            stub.__path__ = [str(REPO_ROOT / rel)]
            sys.modules[name] = stub

    from custom_components.action_eu_discounter.infrastructure import (
        html_discovery,
        locale_registry,
    )

    return html_discovery, locale_registry


def fetch(url: str) -> str:
    """HTTPS GET with retries; raises on final failure."""
    for attempt in range(1, 4):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8", errors="replace")
        except (HTTPError, URLError, TimeoutError) as err:
            if attempt == 3:
                raise
            time.sleep(2 * attempt)
            print(f"fetch retry {attempt} for {url}: {err}", file=sys.stderr)
    return ""  # pragma: no cover - loop above either returns or raises


def run_checks() -> dict:
    """Run every live check and return a status dict (never raises)."""
    html_discovery, locale_registry = _load_parser_module()
    locale = locale_registry.get_locale(LOCALE_HREFLANG)

    results: dict[str, dict] = {}
    overall_ok = True

    def record(name: str, ok: bool, note: str) -> None:
        nonlocal overall_ok
        results[name] = {"ok": ok, "note": note}
        if not ok:
            overall_ok = False

    try:
        home_html = fetch(TARGETS["homepage"])
        categories = html_discovery.parse_top_level_categories(locale, home_html)
        record(
            "homepage.categories",
            len(categories) >= 10,
            f"{len(categories)} top-level categories",
        )
        endpoints = html_discovery.discover_storefront_endpoints(locale, home_html)
        record(
            "homepage.moments",
            len(endpoints.moments) >= 2,
            f"{len(endpoints.moments)} moment collections",
        )
    except Exception as err:
        record("homepage", False, f"fetch/parse error: {err}")

    for key in ("weekly_deals", "new_arrivals"):
        try:
            html = fetch(TARGETS[key])
            products = html_discovery.parse_listing_products(locale, html)
            record(
                f"{key}.products",
                len(products) >= 5,
                f"{len(products)} products",
            )
            priced = sum(item.price is not None for item in products)
            record(
                f"{key}.prices",
                bool(products) and priced == len(products),
                f"{priced}/{len(products)} with price",
            )
            next_page = html_discovery.parse_next_page_url(html, TARGETS[key])
            record(
                f"{key}.pagination",
                next_page is not None or len(products) < 20,
                f"next page: {next_page or 'none'}",
            )
        except Exception as err:
            record(key, False, f"fetch/parse error: {err}")

    try:
        html = fetch(TARGETS["recalls"])
        recalls = html_discovery.parse_recall_cards(locale, html)
        record(
            "recalls.cards",
            True,  # Zero recalls is a valid state; we only check the parser didn't crash.
            f"{len(recalls)} recall cards",
        )
    except Exception as err:
        record("recalls", False, f"fetch/parse error: {err}")

    try:
        html = fetch(TARGETS["stores"])
        stores = html_discovery.parse_store_coordinates(html)
        record(
            "stores.coordinates",
            len(stores) >= 100,
            f"{len(stores)} store coordinates",
        )
    except Exception as err:
        record("stores", False, f"fetch/parse error: {err}")

    return {
        "schema_version": 1,
        "overall_ok": overall_ok,
        "last_checked_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hreflang": LOCALE_HREFLANG,
        "checks": results,
    }


def write_badge_endpoint(status: dict) -> None:
    """Also write a Shields.io-compatible endpoint JSON next to the full status.

    Shields' ``endpoint`` badge requires the dict shape
    ``{"schemaVersion":1, "label":..., "message":..., "color":...}``. We render the last
    successful UTC date (``YYYY-MM-DD``) and colour by overall_ok.
    """
    label = "action.com API"
    message = status["last_checked_utc"][:10] if status.get("overall_ok") else "drift detected"
    color = "brightgreen" if status.get("overall_ok") else "red"
    endpoint_path = REPO_ROOT / ".github" / "api_status_badge.json"
    endpoint_path.write_text(
        json.dumps(
            {"schemaVersion": 1, "label": label, "message": message, "color": color},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    status = run_checks()
    # The undocumented app API is diagnostic only until its live contract is verified.
    # Do not let an unavailable preview invalidate the established website checks.
    import runpy
    probe = runpy.run_path(str(REPO_ROOT / "tests" / "live_app_api_probe.py"))
    status["app_api_probe"] = probe["run_probe"]()
    # Keep the public leaflet diagnostic separate from authenticated customer data.
    status["leaflet_probe"] = probe["probe_public_leaflet"]()
    status["oidc_metadata"] = probe["probe_oidc_metadata"]()
    STATUS_PATH.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    write_badge_endpoint(status)
    print(json.dumps(status, indent=2))
    # Allow a manual run to still exit 0 for convenience in CI's artifact publish step.
    if os.environ.get("ACTION_LIVE_CHECK_STRICT", "1") == "1":
        return 0 if status["overall_ok"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
