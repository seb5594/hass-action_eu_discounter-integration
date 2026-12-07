"""Async HTTP client wrapping Home Assistant's aiohttp ClientSession."""

from __future__ import annotations

import logging
from http.cookies import SimpleCookie
from typing import Any
from urllib.parse import urljoin, urlsplit

from aiohttp import ClientError, ClientSession

_LOGGER = logging.getLogger(__name__)

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)


DEFAULT_RETRY_AFTER_SECONDS = 300


def _graphql_error_summary(payload: Any) -> list[str]:
    """Extract short GraphQL error messages without logging headers or credentials."""
    if not isinstance(payload, dict) or not isinstance(payload.get("errors"), list):
        return []
    summaries = []
    for error in payload["errors"][:3]:
        if not isinstance(error, dict):
            continue
        message = str(error.get("message") or "GraphQL error").replace("\n", " ")[:180]
        extensions = error.get("extensions")
        code = extensions.get("code") if isinstance(extensions, dict) else None
        summaries.append(f"{code}: {message}" if code else message)
    return summaries


def _parse_retry_after(header_value: str | None) -> int:
    """Parse a ``Retry-After`` header (seconds) with a safe default fallback."""
    if header_value and header_value.strip().isdigit():
        return int(header_value.strip())
    return DEFAULT_RETRY_AFTER_SECONDS


class ActionHttpError(Exception):
    """Raised when an upstream Action.com HTTP request fails."""

    def __init__(
        self,
        message: str,
        retry_after: int | None = None,
        *,
        status: int | None = None,
        graphql_errors: tuple[str, ...] = (),
    ) -> None:
        super().__init__(message)
        self.retry_after = retry_after
        self.status = status
        self.graphql_errors = graphql_errors


class ActionHttpClient:
    """Lightweight async HTTP transport with cookie and Retry-After support."""

    def __init__(self, session: ClientSession) -> None:
        self._session = session
        self._cookies: dict[str, str] = {}
        self._bearer: str | None = None

    def set_bearer(self, token: str | None) -> None:
        """Set an explicitly authorized token for the private Action.com API only."""
        self._cookies.clear()
        self._bearer = token

    def set_cookie_header(self, raw_cookie: str | None) -> None:
        """Store raw session cookies for authenticated requests."""
        self._cookies.clear()
        self._bearer = None
        if not raw_cookie:
            return
        for part in raw_cookie.split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                self._cookies[k.strip()] = v.strip()

    def cookie_header(self) -> str:
        """Return the currently retained Action.com cookie header."""
        return "; ".join(f"{key}={value}" for key, value in self._cookies.items())

    async def refresh_auth_cookie(self, hreflang: str) -> str | None:
        """Use Action.com's own cookie refresh endpoint and retain rotated cookies."""
        if not self._cookies.get("tokensId") or not self._cookies.get("refreshToken"):
            return None

        use_oidc = self._cookies.get("oidcMigration", "").casefold() == "true"
        refresh_path = "/api/auth/oidc/refresh" if use_oidc else "/api/auth/refresh"
        url = f"https://www.action.com{refresh_path}"
        headers = {
            "User-Agent": DEFAULT_USER_AGENT,
            "Accept": "application/json",
            "Origin": "https://www.action.com",
            "Referer": f"https://www.action.com/{hreflang}/",
        }
        try:
            async with self._session.post(
                url,
                headers=headers,
                cookies=self._cookies,
                allow_redirects=False,
                timeout=20,
            ) as response:
                if response.status == 401:
                    return None
                if response.status == 429:
                    raise ActionHttpError(
                        "Action.com session refresh rate limited",
                        retry_after=_parse_retry_after(response.headers.get("Retry-After")),
                    )
                response.raise_for_status()
                self._merge_set_cookie_headers(response.headers.getall("Set-Cookie", []))
                return self.cookie_header()
        except (ClientError, TimeoutError) as err:
            _LOGGER.debug("Action.com session refresh failed: %s", err)
            raise ActionHttpError("Action.com session refresh request failed") from err

    def _merge_set_cookie_headers(self, headers: list[str]) -> None:
        """Merge token rotations and deletions into the retained request cookies."""
        for header in headers:
            parsed = SimpleCookie()
            try:
                parsed.load(header)
            except Exception:  # noqa: BLE001 - malformed upstream cookie is ignored
                continue
            for name, morsel in parsed.items():
                if morsel["max-age"] == "0" or not morsel.value:
                    self._cookies.pop(name, None)
                else:
                    self._cookies[name] = morsel.value

    async def get_text(self, url: str, headers: dict[str, str] | None = None) -> str:
        """Perform an HTTP GET request and return UTF-8 HTML/text."""
        req_headers = {"User-Agent": DEFAULT_USER_AGENT}
        if headers:
            req_headers.update(headers)
        try:
            async with self._session.get(
                url,
                headers=req_headers,
                cookies=(self._cookies or None) if urlsplit(url).netloc == "www.action.com" else None,
                allow_redirects=not bool(self._cookies),
                timeout=20,
            ) as response:
                if response.status == 429:
                    raise ActionHttpError(
                        f"Rate limited on {url}",
                        retry_after=_parse_retry_after(response.headers.get("Retry-After")),
                    )
                response.raise_for_status()
                return await response.text()
        except (ClientError, TimeoutError) as err:
            _LOGGER.debug("HTTP GET failed for %s: %s", url, err)
            raise ActionHttpError(f"Failed to fetch {url}: {err}") from err

    async def post_json(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Perform an HTTP POST with JSON payload and return parsed JSON."""
        req_headers = {
            "User-Agent": DEFAULT_USER_AGENT,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if headers:
            req_headers.update(headers)
        if self._bearer and url == "https://www.action.com/api/graphql":
            req_headers["Authorization"] = "Bearer " + self._bearer
        response_status = None
        graphql_errors: tuple[str, ...] = ()
        try:
            async with self._session.post(
                url,
                json=payload,
                headers=req_headers,
                cookies=(self._cookies or None) if urlsplit(url).netloc == "www.action.com" else None,
                allow_redirects=False,
                timeout=20,
            ) as response:
                response_status = response.status
                if response.status >= 400:
                    try:
                        error_payload = await response.json(content_type=None)
                    except (TypeError, ValueError):
                        error_payload = None
                    graphql_errors = tuple(_graphql_error_summary(error_payload))
                    _LOGGER.debug(
                        "Action.com POST returned an unsuccessful response: operation=%s, client_version=%s, status=%s, content_type=%s, graphql_errors=%s",
                        payload.get("operationName", "unknown"),
                        req_headers.get("x-client-version", "unknown"),
                        response.status,
                        response.content_type,
                        _graphql_error_summary(error_payload),
                    )
                if response.status == 429:
                    raise ActionHttpError(
                        f"Rate limited on {url}",
                        retry_after=_parse_retry_after(response.headers.get("Retry-After")),
                        status=response.status,
                        graphql_errors=graphql_errors,
                    )
                response.raise_for_status()
                data = await response.json()
                return data if isinstance(data, dict) else {"data": data}
        except (ClientError, TimeoutError, ValueError) as err:
            if url == "https://www.action.com/api/graphql":
                _LOGGER.debug(
                    "HTTP POST JSON failed for %s operation=%s client_version=%s: %s",
                    url,
                    payload.get("operationName", "unknown"),
                    req_headers.get("x-client-version", "unknown"),
                    err,
                )
            else:
                _LOGGER.debug("HTTP POST JSON failed for %s: %s", url, err)
            raise ActionHttpError(
                f"Failed to post to {url}: {err}",
                status=response_status or getattr(err, "status", None),
                graphql_errors=graphql_errors,
            ) from err


    async def get_public_page(self, url: str) -> tuple[str, str, str | None]:
        """Read public viewer content with same-origin redirects and cursor metadata."""
        origin = urlsplit(url)
        if origin.scheme != "https" or not origin.hostname or not origin.hostname.endswith(".publications.action.com") or origin.netloc != origin.hostname:
            raise ActionHttpError("Unexpected publication origin")
        try:
            for _ in range(5):
                async with self._session.get(url, headers={"User-Agent": DEFAULT_USER_AGENT},
                                             allow_redirects=False, timeout=12) as response:
                    if response.status in (301, 302, 303, 307, 308):
                        url = urljoin(url, response.headers.get("Location", ""))
                        target = urlsplit(url)
                        if target.scheme != "https" or target.netloc != origin.netloc:
                            raise ActionHttpError("Publication redirected outside its public origin")
                        continue
                    if response.status == 429:
                        raise ActionHttpError("Publication rate limited",
                            retry_after=_parse_retry_after(response.headers.get("Retry-After")))
                    response.raise_for_status()
                    if response.status != 200:
                        raise ActionHttpError("Publication did not return a public document")
                    return await response.text(), str(response.url), response.headers.get("X-Next-Page")
        except (ClientError, TimeoutError) as err:
            raise ActionHttpError("Public publication unavailable") from err
        raise ActionHttpError("Too many publication redirects")
