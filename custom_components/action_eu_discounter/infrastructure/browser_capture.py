"""Browser-side cookie capture via the Dynamic Browser Helper v2 API.

This is the second user-facing sign-in path offered by the Action.com integration. Unlike
:mod:`direct_login`, it never asks for the operator's password. The flow instead:

1. Reserves a cookie-capture job on the Dynamic Browser Helper
   (``get_api(hass, version=2).start_capture(...)``) which returns the per-request
   bookmarklet URL the helper's panel will display.
2. Hands the operator a numbered walk-through: tap the sign-in link, log in to Action.com
   as usual in your own browser, then tap the bookmark that got saved.
3. The bookmark navigates back to Home Assistant's ``/api/dynamic_browser_helper/capture``
   endpoint with the ``Cookie`` header as a query parameter; the helper validates and
   stores it, and resolves the pending ``wait_for_cookies`` future this adapter awaits.

The path is **reCAPTCHA-proof by construction** because the operator uses their own
real browser session; Google's invisible v2 cannot distinguish that from any other
day-to-day sign-in. It needs no password (useful for shared household accounts where
only one member knows the credentials) and no managed worker.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant
from homeassistant.helpers.network import NoURLAvailableError, get_url

from .direct_login import _localised_signin_path

if TYPE_CHECKING:
    from custom_components.dynamic_browser_helper.domain.models import (
        CaptureResult,
        Principal,
    )

DBH_DOMAIN = "dynamic_browser_helper"
DBH_API_VERSION = 2
WEBSITE_ORIGIN = "https://www.action.com"
DEFAULT_TIMEOUT = 600


class BrowserCaptureUnavailable(Exception):
    """Report that DBH v2 isn't installed/loaded or the profile mismatches."""


class BrowserCaptureFailed(Exception):
    """Report that the operator never completed the capture within the timeout."""


@dataclass(frozen=True, slots=True)
class BrowserCaptureResult:
    """What the Action.com coordinator stores after a successful capture."""

    cookie_header: str = field(repr=False)
    origin: str = ""
    captured_at: datetime = field(default_factory=lambda: datetime.now(UTC))


def _signin_url(hreflang: str) -> str:
    """Return the localized Action.com sign-in URL used as the capture ``start_url``."""
    return f"{WEBSITE_ORIGIN}/{hreflang}/{_localised_signin_path(hreflang)}"


def _hass_base_url(hass: HomeAssistant) -> str:
    """Return the externally reachable base URL the bookmarklet should target."""
    try:
        return get_url(hass, allow_external=True, allow_internal=True, require_ssl=True)
    except NoURLAvailableError:
        return get_url(hass, allow_external=True, allow_internal=True, require_ssl=False)


def _cookie_header_from_values(values: dict[str, str]) -> str:
    """Reassemble a parsed cookie mapping into a ``name=value; …`` header."""
    return "; ".join(f"{name}={value}" for name, value in values.items())


def _load_dbh_v2(hass: HomeAssistant):
    """Return ``(api, models)`` of the loaded DBH v2 integration or ``None``."""
    try:
        from custom_components.dynamic_browser_helper import runtime
        from custom_components.dynamic_browser_helper.domain import models
    except ImportError:
        return None

    try:
        api = runtime.get_api(hass, version=DBH_API_VERSION)
    except models.InteractionError:
        return None
    return api, models


async def start_capture(
    hass: HomeAssistant,
    *,
    principal: Principal,
    hreflang: str,
    timeout: int = DEFAULT_TIMEOUT,
) -> tuple[str, str]:
    """Start a DBH v2 capture and return ``(request_id, bookmarklet)``."""
    loaded = _load_dbh_v2(hass)
    if loaded is None:
        raise BrowserCaptureUnavailable
    api, models = loaded

    from .bookmarklet_proxy import build_bookmarklet  # local - prevents cycle

    hass_url = _hass_base_url(hass)
    try:
        status = api.start_capture(
            api.profile.profile_id,
            principal,
            start_url=_signin_url(hreflang),
            bookmarklet_factory=lambda request_id: build_bookmarklet(hass_url, request_id),
            timeout=timeout,
        )
    except models.InteractionError as err:
        raise BrowserCaptureUnavailable from err

    if not status.bookmarklet:
        raise BrowserCaptureUnavailable
    return status.request_id, status.bookmarklet


async def wait_for_capture(
    hass: HomeAssistant,
    *,
    request_id: str,
    principal: Principal,
    timeout: float,
) -> BrowserCaptureResult:
    """Await the operator's capture completion and return the stored cookie header."""
    loaded = _load_dbh_v2(hass)
    if loaded is None:
        raise BrowserCaptureUnavailable
    api, models = loaded

    try:
        result: CaptureResult = await api.wait_for_cookies(
            request_id, principal, timeout=timeout
        )
    except models.InteractionError as err:
        raise BrowserCaptureFailed from err

    return BrowserCaptureResult(
        cookie_header=_cookie_header_from_values(result.cookies.values),
        origin=result.origin or WEBSITE_ORIGIN,
    )
