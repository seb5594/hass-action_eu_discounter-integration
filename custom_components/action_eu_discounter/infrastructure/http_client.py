"""Async HTTP client wrapping Home Assistant's aiohttp ClientSession."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urljoin, urlsplit

from aiohttp import ClientError, ClientSession

_LOGGER = logging.getLogger(__name__)

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
)


DEFAULT_RETRY_AFTER_SECONDS = 300


def _parse_retry_after(header_value: str | None) -> int:
    """Parse a ``Retry-After`` header (seconds) with a safe default fallback."""
    if header_value and header_value.strip().isdigit():
        return int(header_value.strip())
    return DEFAULT_RETRY_AFTER_SECONDS


class ActionHttpError(Exception):
    """Raised when an upstream Action.com HTTP request fails."""

    def __init__(self, message: str, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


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

    async def get_authenticated_action_html(self, url: str) -> str:
        """Fetch an authenticated Action.com page without forwarding cookies elsewhere."""
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc != "www.action.com":
            raise ActionHttpError("Unexpected Action.com receipt page URL")
        if not self._cookies:
            raise ActionHttpError("The original receipt page requires an Action.com session cookie")
        try:
            async with self._session.get(
                url,
                headers={
                    "User-Agent": DEFAULT_USER_AGENT,
                    "Accept": "text/html,application/xhtml+xml",
                },
                cookies=self._cookies,
                allow_redirects=False,
                timeout=20,
            ) as response:
                if response.status == 429:
                    raise ActionHttpError(
                        "Action.com receipt page is rate limited",
                        retry_after=_parse_retry_after(response.headers.get("Retry-After")),
                    )
                if response.status in (301, 302, 303, 307, 308):
                    raise ActionHttpError("Action.com redirected the receipt page; check the session cookie")
                response.raise_for_status()
                if "html" not in response.headers.get("Content-Type", "").lower():
                    raise ActionHttpError("Action.com did not return an HTML receipt page")
                return await response.text()
        except (ClientError, TimeoutError) as err:
            _LOGGER.debug("Could not fetch original Action.com receipt page: %s", err)
            raise ActionHttpError("Failed to fetch the original Action.com receipt page") from err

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
        try:
            async with self._session.post(
                url,
                json=payload,
                headers=req_headers,
                cookies=(self._cookies or None) if urlsplit(url).netloc == "www.action.com" else None,
                allow_redirects=False,
                timeout=20,
            ) as response:
                if response.status == 429:
                    raise ActionHttpError(
                        f"Rate limited on {url}",
                        retry_after=_parse_retry_after(response.headers.get("Retry-After")),
                    )
                response.raise_for_status()
                data = await response.json()
                return data if isinstance(data, dict) else {"data": data}
        except (ClientError, TimeoutError, ValueError) as err:
            _LOGGER.debug("HTTP POST JSON failed for %s: %s", url, err)
            raise ActionHttpError(f"Failed to post to {url}: {err}") from err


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
