"""Open a fresh desktop browser for an authorized Action integration setup."""

from __future__ import annotations

import asyncio
import getpass
import ipaddress
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from cryptography.fernet import Fernet
from playwright.async_api import Error as BrowserError
from playwright.async_api import async_playwright

_ACTION_ORIGIN = "https://www.action.com"
_RECEIPT_URL = f"{_ACTION_ORIGIN}/api/graphql"
_COOKIE_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+\Z")
_WEBHOOK = re.compile(r"/api/webhook/[0-9a-f]{64}\Z")
_PAIRING_KEY = re.compile(r"[A-Za-z0-9_-]{43}\Z")
_LOGIN_PATH = re.compile(r"/[a-z]{2}-[a-z]{2}/[a-z-]+/\Z")


class PairingError(Exception):
    """Display a short error without URLs or account data."""


class NoRedirect(HTTPRedirectHandler):
    """Keep the one-time pairing and session on the chosen Home Assistant origin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def pairing_endpoint(value: str) -> tuple[str, str]:
    """Take the bearer key from the fragment and require a protected connection."""
    try:
        parsed = urlsplit(value.strip())
        host = parsed.hostname
        port = parsed.port
    except ValueError:
        raise PairingError("Enter the pairing URL shown in Home Assistant.") from None
    if not host or port == 0 or parsed.username or parsed.password or parsed.query:
        raise PairingError("Enter the pairing URL shown in Home Assistant.")
    if not _WEBHOOK.fullmatch(parsed.path) or not _PAIRING_KEY.fullmatch(parsed.fragment):
        raise PairingError("Enter the pairing URL shown in Home Assistant.")
    if parsed.scheme != "https":
        try:
            loopback = host == "localhost" or ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = False
        if parsed.scheme != "http" or not loopback:
            raise PairingError("Home Assistant needs HTTPS for a connection across the network.")
    return urlunsplit(parsed._replace(fragment="")), parsed.fragment


def cookie_header(cookies: list[dict]) -> str:
    """Prepare a receipt-scoped session from the companion's disposable context."""
    pairs: dict[str, str] = {}
    for cookie in sorted(cookies, key=lambda item: -len(item["path"])):
        name, value = cookie["name"], cookie["value"]
        if (
            cookie.get("partitionKey") is None
            and _COOKIE_NAME.fullmatch(name)
            and all(32 <= ord(char) <= 126 and char != ";" for char in value)
        ):
            pairs.setdefault(name, value)
    return "; ".join(f"{name}={value}" for name, value in pairs.items())


def send(endpoint: str, key: str, data: bytes | None = None) -> tuple[int, bytes]:
    headers = {"X-Action-Session-Key": key}
    if data is not None:
        headers["Content-Type"] = "application/octet-stream"
    request = Request(endpoint, data=data, headers=headers)
    try:
        with build_opener(NoRedirect()).open(request, timeout=16) as response:
            return response.status, response.read(4096)
    except HTTPError as error:
        return error.code, b""
    except (TimeoutError, URLError):
        raise PairingError(
            "Could not reach Home Assistant. Check its URL and connection."
        ) from None


async def run(endpoint: str, key: str) -> None:
    status, payload = await asyncio.to_thread(send, endpoint, key)
    if status != 200:
        raise PairingError("The pairing was declined. Start a new sign-in in Home Assistant.")
    try:
        config = json.loads(payload)
        login_url = config["login_url"]
        path = login_url.removeprefix(_ACTION_ORIGIN)
        if not login_url.startswith(_ACTION_ORIGIN) or not _LOGIN_PATH.fullmatch(path):
            raise ValueError
        expires = min(int(config["expires_in"]), 600)
    except (KeyError, TypeError, ValueError):
        raise PairingError("Home Assistant returned an invalid Action sign-in request.") from None

    cipher = Fernet(key + "=")
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=False, chromium_sandbox=True)
        try:
            context = await browser.new_context()
            page = await context.new_page()
            await page.goto(login_url, wait_until="domcontentloaded")
            print("Sign in on Action. Return to Home Assistant when it confirms access.")
            last_rejected = None
            retry_at = 0.0
            loop = asyncio.get_running_loop()
            deadline = loop.time() + expires
            while loop.time() < deadline and context.pages:
                await asyncio.sleep(3)
                session = cookie_header(await context.cookies(_RECEIPT_URL))
                if not session or (session == last_rejected and loop.time() < retry_at):
                    continue
                encrypted = cipher.encrypt(session.encode("ascii"))
                status, _ = await asyncio.to_thread(send, endpoint, key, encrypted)
                if status == 204:
                    print("Home Assistant verified access. Your Action session is connected.")
                    return
                if status == 422:
                    last_rejected = session
                    retry_at = loop.time() + 15
                elif status != 429:
                    raise PairingError("The Home Assistant sign-in expired or was closed.")
        finally:
            await browser.close()
    raise PairingError("The browser closed or sign-in timed out. Start a new request to try again.")


def main() -> None:
    try:
        endpoint, key = pairing_endpoint(getpass.getpass("Home Assistant pairing URL: "))
        asyncio.run(run(endpoint, key))
    except PairingError as error:
        raise SystemExit(str(error)) from None
    except BrowserError:
        raise SystemExit(
            "Could not open Chromium. Run 'python -m playwright install chromium' "
            "from the same Python environment and try again."
        ) from None


if __name__ == "__main__":
    main()
