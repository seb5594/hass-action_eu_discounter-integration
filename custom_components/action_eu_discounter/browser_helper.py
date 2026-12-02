"""Bridge Action's authorized OAuth flow to the optional Dynamic Browser Helper."""

from __future__ import annotations

from contextlib import suppress
from hmac import compare_digest
from urllib.parse import parse_qs, urlsplit

from homeassistant.components.http import KEY_HASS_USER, current_request
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers.config_entry_oauth2_flow import AUTH_CALLBACK_PATH

from .const import DOMAIN
from .infrastructure.oauth_authorization import AUTHORIZE_URL

HELPER_DOMAIN = "dynamic_browser_helper"
HELPER_API_VERSION = 1


def get_browser_helper(hass, *, start_url=AUTHORIZE_URL):
    """Return the versioned helper and authenticated operator when usable."""
    if not any(
        entry.state is ConfigEntryState.LOADED
        for entry in hass.config_entries.async_entries(HELPER_DOMAIN)
    ):
        return None

    request = current_request.get()
    user = request.get(KEY_HASS_USER) if request is not None else None
    if user is None or not user.is_active or user.system_generated:
        return None

    try:
        from custom_components.dynamic_browser_helper import runtime
        from custom_components.dynamic_browser_helper.domain import models
    except ImportError:
        return None

    try:
        api = runtime.get_api(hass, version=HELPER_API_VERSION)
    except models.InteractionError:
        return None

    profile = api.profile
    if (
        profile.caller_domain != DOMAIN
        or profile.start_url != start_url
        or not (user.is_admin or user.id == profile.recipient_user_id)
    ):
        return None
    return api, models.Principal(user.id, user.is_admin)


def open_action_website(hass, url):
    """Offer the helper panel for a profile approved for the exact storefront URL."""
    context = get_browser_helper(hass, start_url=url)
    if context is None:
        return None

    from custom_components.dynamic_browser_helper.const import PANEL_PATH
    from custom_components.dynamic_browser_helper.domain.models import InteractionError

    api, principal = context
    try:
        request = api.start(api.profile.profile_id, principal)
    except InteractionError:
        return None

    def close():
        with suppress(InteractionError):
            api.cancel(request.request_id, principal)

    return f"/{PANEL_PATH}", close


class BrowserHelperUnavailable(Exception):
    """Report that the helper could not create an Action interaction."""


class BrowserHelperAttempt:
    """Hold the capability for one Action OAuth callback entirely server-side."""

    def __init__(self, api, principal, flow_id, authorization_url, *, entry=None):
        from custom_components.dynamic_browser_helper.const import PANEL_PATH
        from custom_components.dynamic_browser_helper.domain import models

        self._models = models
        self.api = api
        self.principal = principal
        self.flow_id = flow_id
        self.panel_url = f"/{PANEL_PATH}"
        self.binding = models.CallerBinding(
            DOMAIN,
            flow_id,
            account_id=(entry.data.get("oauth_token") or {}).get("account_fingerprint")
            if entry is not None
            else None,
            entry_id=entry.entry_id if entry is not None else None,
        )
        state = parse_qs(urlsplit(authorization_url).query).get("state")
        if not state:
            raise BrowserHelperUnavailable
        self._state = state[0]
        try:
            self.handle, _ = api.start_flow(
                api.profile.profile_id, principal, self.binding, url=authorization_url
            )
        except models.InteractionError:
            raise BrowserHelperUnavailable from None

    def is_waiting(self) -> bool:
        """Check whether the helper still accepts a provider callback."""
        try:
            status = self.api.status(self.handle.request_id, self.principal)
        except self._models.InteractionError:
            return False
        return status.status is self._models.Status.AWAITING_USER

    def accepts_callback(self, data) -> bool:
        """Accept only the Core callback for the signed state issued for this attempt."""
        request = current_request.get()
        if (
            request is None
            or request.method != "GET"
            or request.path != AUTH_CALLBACK_PATH
            or not isinstance(data, dict)
        ):
            return False
        state = request.query.get("state", "")
        claims = data.get("state")
        return (
            state.isascii()
            and compare_digest(state, self._state)
            and isinstance(claims, dict)
            and claims.get("flow_id") == self.flow_id
        )

    def cancel(self) -> None:
        """Release a pending attempt when the provider declines authorization."""
        with suppress(self._models.InteractionError):
            self.api.cancel(self.handle.request_id, self.principal)

    async def verify(self, verifier, reference: str) -> str | None:
        """Bind validated account access to this flow and consume it once."""

        async def verify_provider():
            fingerprint = await verifier()
            return self._models.VerifiedResult(fingerprint, reference)

        try:
            status = await self.api.verify(self.handle, self.binding, verify_provider)
            if status.status is self._models.Status.SUCCEEDED:
                result = self.api.consume_result(self.handle, self.binding)
                if compare_digest(result.reference, reference):
                    return None
            if status.error_code == "account_mismatch":
                return "browser_helper_account_mismatch"
        except self._models.InteractionError:
            pass
        return "browser_helper_incomplete"
