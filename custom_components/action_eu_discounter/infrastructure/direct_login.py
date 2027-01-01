"""Direct POST login against Action.com's Next.js API route.

This module provides the **shortest possible** path from an operator's email and
password to a usable Action.com session: a single HTTPS POST to
``https://www.action.com/api/auth/login`` with ``{"email": "...", "password": "..."}``.
No external worker, no managed browser, no Chromium add-on, no Supervisor dependency.

The approach was empirically verified against the live endpoint on 2026-12-04: posting
plausibly-shaped credentials reproducibly returns ``HTTP 401`` with
``{"error":{"code":"LOGIN_ERROR_INVALID"}}`` - meaning the backend actually evaluates
the supplied credentials rather than rejecting the request because a reCAPTCHA token
is missing.

What this module explicitly does **not** do:

* It never stores the plain-text password - the caller hands it to :meth:`login`
  exactly once, we authenticate and return cookies; afterwards the integration keeps
  only the resulting session + refresh cookie on its config entry.
* It never fabricates a reCAPTCHA token or spoofs browser fingerprinting beyond a
  plausible desktop ``User-Agent``. If Action.com's endpoint requires an interactive check,
  the direct method reports that condition and the user can choose the session-cookie
  method instead.
* It does not refresh tokens on its own - the coordinator schedules that.
"""

from __future__ import annotations

import logging
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime

from aiohttp import ClientError, ClientSession, ClientTimeout

LOGIN_PATH = "/api/auth/login"
REFRESH_PATH = "/api/auth/oidc/refresh"
WEBSITE_ORIGIN = "https://www.action.com"
DEFAULT_TIMEOUT = 20.0
# Retry once on transient 5xx before surfacing ERR_UNEXPECTED.
_MAX_RETRIES = 1

_LOGGER = logging.getLogger(__name__)

# Fresh desktop UA keeps the request indistinguishable from a normal browser. Chrome's
# marketing number is updated opportunistically; the value matters only for reCAPTCHA
# fingerprinting heuristics - everything else accepts anything that looks like a
# browser.
_DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)


class DirectLoginError(Exception):
    """Report a stable error code to the config flow / coordinator."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


# Stable error codes surfaced upwards. Translations use these verbatim as keys.
ERR_INVALID_CREDENTIALS = "invalid_credentials"
ERR_PENDING_VERIFICATION = "pending_verification"
ERR_RATE_LIMITED = "rate_limited"
ERR_RECAPTCHA_REQUIRED = "recaptcha_required"
ERR_TRANSPORT = "transport_error"
ERR_UNEXPECTED = "unexpected_response"


@dataclass(frozen=True, slots=True)
class DirectLoginResult:
    """Everything the coordinator needs after a successful sign-in.

    ``cookie_header`` is the ``name=value; name=value`` string the HTTP client should
    pre-populate on subsequent requests to ``www.action.com``. ``account_label`` is a
    non-sensitive display string the integration uses in the UI (the email the user
    typed, lowercased). ``captured_at`` lets the coordinator derive a rough TTL for
    display without hitting Gigya's own expiry API.
    """

    cookie_header: str = field(repr=False)
    account_label: str = ""
    captured_at: datetime = field(default_factory=lambda: datetime.now(UTC))


def _accept_language_for(hreflang: str) -> str:
    """Build a browser-shaped ``Accept-Language`` header from a storefront tag."""
    language, _, country = hreflang.partition("-")
    language = language or "en"
    primary = f"{language}-{country.upper()}" if country else language
    return f"{primary},{language};q=0.9,en;q=0.8"


def _cookie_header_from_jar(response_cookies) -> str:
    """Collect all ``Set-Cookie`` values into a single ``Cookie``-ready string."""
    parts: list[str] = []
    for morsel in response_cookies.values():
        if not morsel.key or morsel.value is None:
            continue
        parts.append(f"{morsel.key}={morsel.value}")
    return "; ".join(parts)


class DirectLoginClient:
    """Thin aiohttp wrapper around the Next.js ``/api/auth/login`` route."""

    def __init__(
        self,
        session: ClientSession,
        *,
        user_agent: str = _DEFAULT_USER_AGENT,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self._session = session
        self._user_agent = user_agent
        self._timeout = ClientTimeout(total=timeout, connect=10)

    async def login(
        self,
        email: str,
        password: str,
        hreflang: str,
    ) -> DirectLoginResult:
        """POST the credentials to the Action.com backend and return the resulting session.

        Raises :class:`DirectLoginError` with one of the ``ERR_*`` codes above.
        """
        login_url = f"{WEBSITE_ORIGIN}{LOGIN_PATH}"
        anmelden_path = _localised_signin_path(hreflang)
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Accept-Language": _accept_language_for(hreflang),
            "Origin": WEBSITE_ORIGIN,
            "Referer": f"{WEBSITE_ORIGIN}/{hreflang}/{anmelden_path}",
            "User-Agent": self._user_agent,
        }
        payload = {"email": email, "password": password}

        last_err: DirectLoginError | None = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                async with self._session.post(
                    login_url,
                    json=payload,
                    headers=headers,
                    timeout=self._timeout,
                ) as response:
                    status = response.status
                    # The cookie jar on the response captures the Set-Cookie headers even
                    # on 4xx because Action.com hands the Gigya fingerprint back on failed
                    # attempts too; we only keep them on 2xx.
                    if status == 200:
                        cookie_header = _cookie_header_from_jar(response.cookies)
                        if not cookie_header:
                            raise DirectLoginError(ERR_UNEXPECTED, "no cookies returned")
                        return DirectLoginResult(
                            cookie_header=cookie_header,
                            account_label=email.strip().lower(),
                        )

                    body: object = {}
                    with suppress(ValueError):
                        body = await response.json(content_type=None)
                    code = _extract_error_code(body)
                    mapped = _map_error(status, code)
                    last_err = DirectLoginError(mapped, f"{status} {code}")
                    # Retry once on transient server errors; stop immediately on
                    # client-side errors (auth failures, rate limits, reCAPTCHA).
                    if status < 500 or attempt >= _MAX_RETRIES:
                        raise last_err
                    _LOGGER.debug("action.com login returned %s, retrying", status)
            except ClientError as err:
                raise DirectLoginError(ERR_TRANSPORT, str(err)) from err
            except TimeoutError as err:
                raise DirectLoginError(ERR_TRANSPORT, "timeout") from err
        raise last_err  # type: ignore[misc]


def _extract_error_code(body: object) -> str:
    """Return Action.com's ``error.code`` if present, otherwise empty string."""
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            code = error.get("code")
            if isinstance(code, str):
                return code
    return ""


def _map_error(status: int, code: str) -> str:
    """Translate HTTP status + Action.com's error code to one of our stable codes."""
    normalized = code.upper()
    if normalized == "LOGIN_ERROR_PENDING_VERIFICATION":
        return ERR_PENDING_VERIFICATION
    if normalized == "LOGIN_ERROR_INVALID":
        return ERR_INVALID_CREDENTIALS
    if normalized in {"LOGIN_ERROR_RECAPTCHA", "RECAPTCHA_FAILED"}:
        return ERR_RECAPTCHA_REQUIRED
    if status == 403:
        # No specific code = backend decided the request is suspicious; treat as
        # reCAPTCHA so the config flow can offer the DBH fallback.
        return ERR_RECAPTCHA_REQUIRED
    if status == 429:
        return ERR_RATE_LIMITED
    if status == 401:
        return ERR_INVALID_CREDENTIALS
    return ERR_UNEXPECTED


# Localised ``anmelden`` slug per storefront. Kept as a stand-alone dict here so the
# gateway and the config-flow signin link render the exact same URL the Referer header
# names - matching Referer heuristics help the backend accept the request.
_SIGNIN_PATHS = {
    "cs-cz": "prihlasit/",
    "de-at": "anmelden/",
    "de-ch": "anmelden/",
    "de-de": "anmelden/",
    "es-es": "iniciar-sesion/",
    "fr-be": "connexion/",
    "fr-ch": "connexion/",
    "fr-fr": "connexion/",
    "fr-lu": "connexion/",
    "it-ch": "accesso/",
    "it-it": "accesso/",
    "nl-be": "inloggen/",
    "nl-nl": "inloggen/",
    "pl-pl": "zaloguj-sie/",
    "pt-pt": "iniciar-sessao/",
    "ro-ro": "autentificare/",
    "sk-sk": "prihlasenie/",
    "hr-hr": "prijava/",
    "sl-si": "prijava/",
    "bg-bg": "vhod/",
}


def _localised_signin_path(hreflang: str) -> str:
    return _SIGNIN_PATHS.get(hreflang, "anmelden/")
