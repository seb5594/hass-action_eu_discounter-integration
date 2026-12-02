"""An isolated login window in the Chromium Home Assistant add-on."""

from __future__ import annotations

import asyncio
import re
from contextlib import suppress
from urllib.parse import urlsplit

from aiohttp import ClientError, ClientSession, ClientWebSocketResponse, WSMsgType

BROWSER_LOGIN_SECONDS = 600
RECEIPT_URL = "https://www.action.com/api/graphql"
ADDON_REPOSITORY_URL = "https://github.com/mincka/ha-addons"
ADDON_URL = f"{ADDON_REPOSITORY_URL}/tree/main/chromium"
_DEBUG_PATH = re.compile(r"/devtools/browser/[A-Za-z0-9-]+")
_COOKIE_NAME = re.compile(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+")


class BrowserLoginError(Exception):
    """The browser session could not be opened or read."""


class BrowserLogin:
    """Keep the browser window tied to a single, time-limited CDP connection."""

    def __init__(self, socket: ClientWebSocketResponse) -> None:
        self._socket = socket
        self._message_id = 0
        self._target_session: str | None = None
        self._timeout = asyncio.get_running_loop().call_later(
            BROWSER_LOGIN_SECONDS, self._expire
        )
        self._lock = asyncio.Lock()

    @property
    def closed(self) -> bool:
        return self._socket.closed

    def _expire(self) -> None:
        asyncio.create_task(self.close())

    @classmethod
    async def open(
        cls, session: ClientSession, endpoint: str, login_url: str
    ) -> BrowserLogin:
        """Open Action in a fresh browser context with a visible Chromium window."""
        browser = None
        try:
            async with asyncio.timeout(12):
                async with session.get(
                    f"{endpoint}/json/version", allow_redirects=False
                ) as response:
                    response.raise_for_status()
                    payload = await response.json()
                path = urlsplit(payload["webSocketDebuggerUrl"]).path
                if not _DEBUG_PATH.fullmatch(path):
                    raise BrowserLoginError
                socket = await session.ws_connect(f"{endpoint}{path}", max_msg_size=1024**2)
                browser = cls(socket)

                context = await browser._command(
                    "Target.createBrowserContext", {"disposeOnDetach": True}
                )
                target = await browser._command(
                    "Target.createTarget",
                    {
                        "url": login_url,
                        "browserContextId": context["browserContextId"],
                        "newWindow": True,
                    },
                )
                target_id = target["targetId"]
                attachment = await browser._command(
                    "Target.attachToTarget", {"targetId": target_id, "flatten": True}
                )
                browser._target_session = attachment["sessionId"]
                await browser._command("Target.activateTarget", {"targetId": target_id})
                return browser
        except (BrowserLoginError, ClientError, KeyError, TypeError, ValueError, TimeoutError) as err:
            if browser:
                await browser.close()
            raise BrowserLoginError from err
        except asyncio.CancelledError:
            if browser:
                await browser.close()
            raise

    async def _command(self, method, params, session_id=None) -> dict:
        async with self._lock, asyncio.timeout(8):
            self._message_id += 1
            request = {"id": self._message_id, "method": method, "params": params}
            if session_id:
                request["sessionId"] = session_id
            await self._socket.send_json(request)
            while True:
                response = await self._socket.receive()
                if response.type != WSMsgType.TEXT:
                    raise BrowserLoginError
                message = response.json()
                if not isinstance(message, dict):
                    raise BrowserLoginError
                if message.get("id") != self._message_id:
                    continue
                result = message.get("result")
                if "error" in message or not isinstance(result, dict):
                    raise BrowserLoginError
                return result

    async def receipt_cookies(self) -> str:
        """Read cookies scoped by Chromium to the receipt API in this window."""
        try:
            result = await self._command(
                "Network.getCookies", {"urls": [RECEIPT_URL]}, self._target_session
            )
            cookies: dict[str, str] = {}
            for cookie in sorted(result["cookies"], key=lambda item: -len(item["path"])):
                name, value = cookie["name"], cookie["value"]
                if "partitionKey" not in cookie and _COOKIE_NAME.fullmatch(name) and not any(
                    char in value for char in ";\r\n"
                ):
                    cookies.setdefault(name, value)
            return "; ".join(f"{name}={value}" for name, value in cookies.items())
        except (ClientError, ConnectionError, KeyError, TypeError, ValueError, TimeoutError) as err:
            raise BrowserLoginError from err

    async def close(self) -> None:
        """Close the DevTools connection and its disposable Chromium context."""
        self._timeout.cancel()
        with suppress(ClientError, ConnectionError, TimeoutError):
            async with asyncio.timeout(3):
                await self._socket.close()
