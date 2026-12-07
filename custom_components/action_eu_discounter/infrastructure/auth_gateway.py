"""Authenticated 'My Action.com' gateway for login, favorites, and digital receipts."""

from __future__ import annotations

import logging
from dataclasses import replace

from ..domain.interfaces import ActionAccountGateway, ActionAuthGateway
from ..domain.models import (
    DigitalReceiptDetail,
    DigitalReceiptSummary,
    LocaleInfo,
    ProductItem,
)
from .app_gateway import ActionAppGateway
from .http_client import ActionHttpClient, ActionHttpError
from .receipt_api import ReceiptAPI

_LOGGER = logging.getLogger(__name__)

# Localized paths to the "My Action.com" account hub, keyed by hrefLang. The hub is a shared
# layout across languages (the slug is translated per market) and serves as our cheap
# cookie-validity probe: an unauthenticated request redirects to the login page, an
# authenticated one returns the hub HTML.
ACCOUNT_HUB_PATHS: dict[str, str] = {
    "cs-cz": "moje-action/",
    "de-at": "mein-action/",
    "de-ch": "mein-action/",
    "de-de": "mein-action/",
    "es-es": "mi-action/",
    "fr-be": "mon-action/",
    "fr-ch": "mon-action/",
    "fr-fr": "mon-action/",
    "fr-lu": "mon-action/",
    "it-ch": "il-mio-action/",
    "it-it": "il-mio-action/",
    "nl-be": "mijn-action/",
    "nl-nl": "mijn-action/",
    "pl-pl": "moje-action/",
    "pt-pt": "a-minha-action/",
    "ro-ro": "contul-meu-action/",
    "sk-sk": "moje-action/",
    "hr-hr": "moj-action/",
    "sl-si": "moj-action/",
    "bg-bg": "moyat-action/",
}


class ActionWebAuthGateway(ActionAuthGateway, ActionAccountGateway):
    """Handles customer authentication, favorites, and digital receipts."""

    def __init__(self, http_client: ActionHttpClient, app_gateway: ActionAppGateway | None = None) -> None:
        self._http = http_client
        self._authenticated = False
        self._receipts = ReceiptAPI(http_client)
        # The public app transport is deliberately separate from the account
        # transport so session cookies never leave the Action.com web origin.
        self._app_gateway = app_gateway
        self._store_details_cache: dict[str, dict] = {}

    @property
    def is_authenticated(self) -> bool:
        return self._authenticated

    async def authenticate(
        self,
        locale: LocaleInfo,
        username: str | None,
        password: str | None,
        session_cookie: str | None = None,
    ) -> bool:
        """Verify the session established by the interactive configuration flow."""
        if session_cookie:
            self._http.set_cookie_header(session_cookie)
            self._authenticated = await self._verify_session_cookie(locale)
            if not self._authenticated:
                _LOGGER.warning(
                    "Action.com session cookie for %s is not valid (or has expired).",
                    locale.hreflang,
                )
            return self._authenticated

        self._authenticated = False
        return False

    async def authenticate_bearer(self, locale: LocaleInfo, token: str) -> bool:
        """Verify the authorized bearer against the existing receipt API."""
        self._http.set_bearer(token)
        self._authenticated = await self._verify_session_cookie(locale)
        if not self._authenticated:
            self._http.set_bearer(None)
        return self._authenticated

    async def refresh_session_cookie(
        self, locale: LocaleInfo, session_cookie: str
    ) -> str | None:
        """Refresh and rotate the Action.com session tokens when possible."""
        self._http.set_cookie_header(session_cookie)
        return await self._http.refresh_auth_cookie(locale.hreflang)

    def clear_authentication(self) -> None:
        """Invalidate runtime credentials without touching public storefront data."""
        self._http.set_bearer(None)
        self._authenticated = False

    async def _verify_session_cookie(self, locale: LocaleInfo) -> bool:
        """Probe the localized account hub to confirm the cookie is authenticated.

        The hub HTML contains a logout control and the customer's first name when the
        session is valid; an unauthenticated visit either redirects to the login page or
        serves the sign-in form. We check cheaply by looking for the common ``logout``
        /``abmelden``/``mijn-action``-style tokens plus the hub path itself in the response.
        """
        # A public account navigation link is not proof of a valid session.
        # Verify access to the actual authenticated receipt API instead.
        try:
            await self._receipts.summaries(locale, 1)
        except ActionHttpError as err:
            # A schema or upstream failure says nothing about whether the cookie
            # is valid. Only an explicit authentication rejection should trigger
            # the expired-session path in the config flow.
            auth_rejection = err.status in {401, 403} or any(
                marker in message.upper()
                for message in err.graphql_errors
                for marker in ("UNAUTHENTICATED", "UNAUTHORIZED", "SESSION EXPIRED")
            )
            if auth_rejection:
                return False
            raise
        return True

    async def fetch_favorites(self, locale: LocaleInfo) -> list[ProductItem]:
        """Fetch customer saved favorites.

        TODO(next-entity):
        Inspect '5. Kundenfavoriten - Action.com.htm' and 'Userfavorites.png' (e.g.
        '/{hreflang}/favoriten/' or GraphQL query) to extract saved ProductItem records.
        """
        if not self._authenticated:
            return []
        _LOGGER.debug("Favorites parser branch pending for %s", locale.hreflang)
        return []

    async def fetch_receipt_summaries(
        self,
        locale: LocaleInfo,
        max_receipts: int = 50,
        stop_on_ids: set[str] | None = None,
    ) -> list[DigitalReceiptSummary]:
        """Fetch paginated digital receipt summaries from Action.com's account API."""
        if not self._authenticated:
            raise PermissionError("Action.com account authentication is required")
        return await self._receipts.summaries(
            locale, max_receipts, stop_on_ids=stop_on_ids
        )

    async def fetch_receipt_detail(
        self,
        locale: LocaleInfo,
        summary: DigitalReceiptSummary,
        include_qr: bool = False,
    ) -> DigitalReceiptDetail:
        """Fetch the product lines for one digital receipt."""
        if not self._authenticated:
            raise PermissionError("Action.com account authentication is required")
        detail, _payload = await self.fetch_receipt_record(
            locale, summary, include_qr=include_qr
        )
        return detail

    async def fetch_receipt_record(
        self,
        locale: LocaleInfo,
        summary: DigitalReceiptSummary,
        include_qr: bool = True,
    ) -> tuple[DigitalReceiptDetail, dict]:
        """Fetch one receipt's official data object, without page-level HTML."""
        if not self._authenticated:
            raise PermissionError("Action.com account authentication is required")
        detail, payload = await self._receipts.detail_record(
            locale, summary, include_qr=include_qr
        )
        if not self._app_gateway or not detail.summary.store_id:
            return detail, payload

        store_id = detail.summary.store_id
        try:
            store = self._store_details_cache.get(store_id)
            if store is None:
                store = await self._app_gateway.store_details_by_id(locale, store_id)
                self._store_details_cache[store_id] = store
            address = store.get("address") if isinstance(store.get("address"), dict) else {}
            street = str(address.get("street") or "").strip()
            number = "".join(str(address.get(key) or "").strip() for key in ("houseNumber", "houseNumberExtra"))
            if street and number:
                street = f"{street} {number}"
            enriched = replace(
                detail.summary,
                store_name=str(store.get("name") or detail.summary.store_name),
                store_street=street or detail.summary.store_street,
                store_postal_code=str(address.get("postalCode") or "").strip() or detail.summary.store_postal_code,
                store_city=str(address.get("city") or "").strip() or detail.summary.store_city,
            )
            detail = replace(detail, summary=enriched)
            return detail, payload
        except (ActionHttpError, KeyError, TypeError, AttributeError) as err:
            # Receipt data remains useful when the optional public enrichment is
            # unavailable or Action changes the store-details contract.
            _LOGGER.debug("Could not enrich receipt %s with store address: %s", summary.receipt_id, err)
            return detail, payload
