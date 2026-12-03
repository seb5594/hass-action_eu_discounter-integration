"""An isolated login window in the Chromium Home Assistant add-on."""

from __future__ import annotations

import asyncio
import json
import os
import stat
import re
from contextlib import suppress
from urllib.parse import urlsplit

from aiohttp import ClientError, ClientSession, UnixConnector

WORKER_SOCKET = "/share/dynamic-browser-helper/control.sock"
BROWSER_LOGIN_SECONDS = 600
RECEIPT_URL = "https://www.action.com/api/graphql"
ADDON_REPOSITORY_URL = "https://github.com/mincka/ha-addons"
ADDON_URL = f"{ADDON_REPOSITORY_URL}/tree/main/chromium"
_DEBUG_PATH = re.compile(r"/devtools/browser/[A-Za-z0-9-]+")
_COOKIE_NAME = re.compile(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+")


PASSWORD_FORM = r"""async (url, email, password) => {
    const expected = new URL(url);
    const onLogin = () => location.origin === 'https://www.action.com' &&
        location.origin === expected.origin &&
        location.pathname.replace(/\/$/, '') === expected.pathname.replace(/\/$/, '');
    if (!onLogin()) return location.href === 'about:blank' ? 'loading' : 'manual';
    const visible = el => el && el.getClientRects().length && !el.disabled;
    const passwords = [...document.querySelectorAll('input[type=password]')].filter(visible);
    if (!passwords.length) return 'loading';
    if (passwords.length !== 1) return 'manual';
    const secret = passwords[0], form = secret.form;
    if (!form || new URL(form.action).origin !== expected.origin) return 'manual';
    const fields = [...form.elements];
    const identity = fields.filter(el => visible(el) && el instanceof HTMLInputElement &&
        (el.type === 'email' || /^(email|username)$/i.test(el.name) ||
         ['email', 'username'].includes(el.autocomplete)));
    const buttons = fields.filter(el => el.type === 'submit' && el.getClientRects().length);
    if (identity.length !== 1 || buttons.length !== 1) return 'manual';
    const button = buttons[0];
    if (button.hasAttribute('formaction') && new URL(button.formAction).origin !== expected.origin)
        return 'manual';
    button.scrollIntoView({block:'center'});
    const r = button.getBoundingClientRect();
    if (!button.contains(document.elementFromPoint(r.x + r.width/2, r.y + r.height/2)))
        return 'manual';
    const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    for (const [el, value] of [[identity[0], email], [secret, password]]) {
        set.call(el, value);
        el.dispatchEvent(new Event('input', {bubbles:true}));
        el.dispatchEvent(new Event('change', {bubbles:true}));
    }
    await new Promise(resolve => setTimeout(resolve, 100));
    if (!onLogin() || !button.isConnected || button.disabled || !form.checkValidity())
        return 'manual';
    button.click();
    return 'submitted';
}"""


def _worker_directory() -> int:
    """Pin the root-owned private socket directory even if its parent is renamed."""
    fd = os.open(os.path.dirname(WORKER_SOCKET), os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        directory = os.fstat(fd)
        sock = os.stat("control.sock", dir_fd=fd, follow_symlinks=False)
        if (directory.st_uid or directory.st_mode & 0o077 or sock.st_uid
                or not stat.S_ISSOCK(sock.st_mode) or sock.st_mode & 0o077):
            raise BrowserLoginError("Unexpected browser socket permissions")
    except BaseException:
        os.close(fd)
        raise
    return fd


class BrowserLoginError(Exception):
    """The browser session could not be opened or read."""


class BrowserLogin:
    """Keep the browser window tied to a single, time-limited CDP connection."""

    def __init__(self, socket) -> None:
        self._socket = socket
        self._client = None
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

                await browser._new_window(login_url)
                return browser
        except (BrowserLoginError, ClientError, KeyError, TypeError, ValueError, TimeoutError) as err:
            if browser:
                await browser.close()
            raise BrowserLoginError from err
        except asyncio.CancelledError:
            if browser:
                await browser.close()
            raise

    @classmethod
    async def local(cls, executable, login_url):
        from .native_chromium import ChromiumPipe

        browser = cls(await ChromiumPipe.open(executable))
        return await browser._prepare(login_url)

    @classmethod
    async def worker(cls, operator, login_url):
        fd = await asyncio.to_thread(_worker_directory)
        session = ClientSession(connector=UnixConnector(path=f"/proc/self/fd/{fd}/control.sock"))
        try:
            async with asyncio.timeout(25):
                socket = await session.ws_connect(
                    "http://localhost/session", headers={"X-Browser-Operator": operator}
                )
        except BaseException:
            await session.close()
            raise
        finally:
            os.close(fd)
        browser = cls(socket)
        browser._client = session
        return await browser._prepare(login_url)

    async def _prepare(self, login_url):
        try:
            await self._new_window(login_url)
        except BaseException:
            await self.close()
            raise
        return self

    async def _new_window(self, login_url):
        context = await self._command(
            "Target.createBrowserContext", {"disposeOnDetach": True}
        )
        target = await self._command(
            "Target.createTarget",
            {
                "url": login_url,
                "browserContextId": context["browserContextId"],
                "newWindow": True,
            },
        )
        target_id = target["targetId"]
        attachment = await self._command(
            "Target.attachToTarget", {"targetId": target_id, "flatten": True}
        )
        self._target_session = attachment["sessionId"]
        await self._command("Target.activateTarget", {"targetId": target_id})

    async def _command(self, method, params, session_id=None) -> dict:
        async with self._lock, asyncio.timeout(8):
            self._message_id += 1
            request = {"id": self._message_id, "method": method, "params": params}
            if session_id:
                request["sessionId"] = session_id
            await self._socket.send_json(request)
            while True:
                message = await self._socket.receive_json()
                if not isinstance(message, dict):
                    raise BrowserLoginError
                if message.get("id") != self._message_id:
                    continue
                result = message.get("result")
                if "error" in message or not isinstance(result, dict):
                    raise BrowserLoginError
                return result

    async def page_command(self, method, params):
        """Expose the current page to the operator-bound helper transport."""
        return await self._command(method, params, self._target_session)

    async def submit_password(self, login_url, email, password):
        """Submit one visible, same-origin login form. Leave other UI to the operator."""
        args = ", ".join(json.dumps(value) for value in (login_url, email, password))
        expression = f"({PASSWORD_FORM})({args})"
        for _ in range(16):
            try:
                reply = await self._command("Runtime.evaluate", {
                    "expression": expression, "returnByValue": True, "awaitPromise": True,
                }, self._target_session)
            except BrowserLoginError:
                # The document may still be navigating.
                return False
            value = reply.get("result", {}).get("value")
            if value != "loading":
                return value == "submitted"
            await asyncio.sleep(.5)
        return False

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
            await self._socket.close()
        if self._client is not None:
            await self._client.close()
