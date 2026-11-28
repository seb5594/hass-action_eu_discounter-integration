"""Authenticated 'My Action' gateway for login, favorites, and digital receipts."""

from __future__ import annotations

import logging

from ..domain.interfaces import ActionAccountGateway, ActionAuthGateway
from ..domain.models import (
    DigitalReceiptDetail,
    DigitalReceiptSummary,
    LocaleInfo,
    ProductItem,
)
from .http_client import ActionHttpClient, ActionHttpError

_LOGGER = logging.getLogger(__name__)

# Localized paths to the "My Action" account hub, keyed by hrefLang. The hub is a shared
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

    def __init__(self, http_client: ActionHttpClient) -> None:
        self._http = http_client
        self._authenticated = False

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
        """Establish an authenticated 'My Action' session.

        Branching logic:
        - Branch A (session_cookie provided): Inject browser/app session cookies and verify
          access to the account hub (e.g. '/{hreflang}/mein-action/'). This bypasses
          interactive Google reCAPTCHA challenges observed on '/{hreflang}/anmelden/'.
        - Branch B (username + password provided): Perform headless auth/OIDC/GraphQL
          login flow if reCAPTCHA is not enforced or token exchange is supported.

        TODO(next-entity):
        Inspect '4. Account Login - Action.com.htm' and 'User Mein Action.png' to confirm
        the exact auth endpoint, OIDC/JWT or cookie names, and reCAPTCHA behavior.
        """
        if session_cookie:
            self._http.set_cookie_header(session_cookie)
            self._authenticated = await self._verify_session_cookie(locale)
            if not self._authenticated:
                _LOGGER.warning(
                    "Action session cookie for %s is not valid (or has expired).",
                    locale.hreflang,
                )
            return self._authenticated

        if username and password:
            # TODO(next-entity): Implement programmatic login flow if possible without
            # interactive reCAPTCHA, or raise ConfigEntryAuthFailed for user re-auth.
            _LOGGER.warning(
                "Programmatic username/password login for %s requires completing the "
                "auth/reCAPTCHA branch in ActionWebAuthGateway.authenticate.",
                locale.hreflang,
            )
            self._authenticated = False
            return False

        self._authenticated = False
        return False

    async def _verify_session_cookie(self, locale: LocaleInfo) -> bool:
        """Probe the localized account hub to confirm the cookie is authenticated.

        The hub HTML contains a logout control and the customer's first name when the
        session is valid; an unauthenticated visit either redirects to the login page or
        serves the sign-in form. We check cheaply by looking for the common ``logout``
        /``abmelden``/``mijn-action``-style tokens plus the hub path itself in the response.
        """
        hub_path = ACCOUNT_HUB_PATHS.get(locale.hreflang, "mein-action/")
        hub_url = locale.base_url + hub_path
        try:
            html = await self._http.get_text(hub_url)
        except ActionHttpError as err:
            _LOGGER.debug("Session verification request failed for %s: %s", hub_url, err)
            return False
        # Localized "log out" / "my account" tokens we know appear on authenticated hubs.
        markers = (
            "logout", "abmelden", "uitlog", "deconnexion", "cerrar sesi",
            "mein-action", "mijn-action", "mi-action",
        )
        lowered = html.lower()
        return any(marker in lowered for marker in markers)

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
    ) -> list[DigitalReceiptSummary]:
        """Fetch paginated digital receipt summaries.

        TODO(next-entity):
        Inspect '6. Meine digitalen Kassenbons _ Action DE.htm' and screenshots
        'Kassenbons 1.png' & 'Kassenbons 2.png':
        1. Extract the initial receipt list (weekday, date, store location, total sum).
        2. Implement pagination matching the 'Mehr anzeigen' (Show more) button/API
           cursor until max_receipts is reached.
        """
        if not self._authenticated:
            return []
        _LOGGER.debug(
            "Receipt list parser branch pending for %s (limit=%s)",
            locale.hreflang,
            max_receipts,
        )
        return []

    async def fetch_receipt_detail(
        self,
        locale: LocaleInfo,
        summary: DigitalReceiptSummary,
    ) -> DigitalReceiptDetail:
        """Fetch line items for a single digital receipt.

        TODO(next-entity):
        Inspect '7. Meine digitalen Kassenbons Detail _ Action DE.htm' and 'Kassenbons 1.png'
        to extract article descriptions, 7-digit article codes, EANs, quantities, and prices.
        """
        _LOGGER.debug(
            "Receipt detail parser branch pending for receipt_id=%s (%s)",
            summary.receipt_id,
            locale.hreflang,
        )
        return DigitalReceiptDetail(summary=summary, line_items=())
