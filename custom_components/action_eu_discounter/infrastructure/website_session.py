"""Pair one Action.com config flow with the user's local browser companion."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from contextlib import suppress
from hmac import compare_digest
from ipaddress import ip_address
from secrets import token_urlsafe
from urllib.parse import urlsplit

from aiohttp import web
from cryptography.fernet import Fernet, InvalidToken
from homeassistant.components import webhook
from homeassistant.core import HomeAssistant
from homeassistant.helpers.network import NoURLAvailableError, get_url

from ..const import DOMAIN

SESSION_SECONDS = 600
SESSION_MAX_BYTES = 16_384
_MAX_PAYLOAD_BYTES = 24_000
_WORKER_HEADER = "X-Action-Session-Key"


class PairingURLUnavailable(Exception):
    """Report that the companion has no protected route to Home Assistant."""


def _companion_base_url(hass: HomeAssistant) -> str:
    try:
        return get_url(hass, require_ssl=True)
    except NoURLAvailableError:
        pass

    try:
        base_url = get_url(hass)
        host = urlsplit(base_url).hostname
        if host == "localhost" or (host and ip_address(host).is_loopback):
            return base_url
    except (NoURLAvailableError, ValueError):
        pass
    raise PairingURLUnavailable


class WebsiteSession:
    """Hold an expiring pairing and only accept a receipt-verified session."""

    def __init__(
        self,
        hass: HomeAssistant,
        login_url: str,
        validate: Callable[[str], Awaitable[bool]],
    ) -> None:
        self._hass = hass
        self._login_url = login_url
        self._validate = validate
        self._webhook_id = webhook.async_generate_id()
        self._key = token_urlsafe(32)
        self._cipher = Fernet(self._key + "=")
        self._deadline = hass.loop.time() + SESSION_SECONDS
        self._paired = False
        self._closed = False
        self._checking = False
        self._next_check = 0.0
        self._receipt_session: asyncio.Future[str] = hass.loop.create_future()
        base_url = _companion_base_url(hass)
        self.url = f"{base_url.rstrip('/')}/api/webhook/{self._webhook_id}#{self._key}"
        webhook.async_register(
            hass,
            DOMAIN,
            "Action.com browser session",
            self._webhook_id,
            self._handle,
            local_only=False,
            allowed_methods=("GET", "POST"),
        )

    async def wait(self) -> str | None:
        """Wait for a validated session and retire the pairing on every exit."""
        try:
            async with asyncio.timeout_at(self._deadline):
                return await self._receipt_session
        except TimeoutError:
            return None
        finally:
            self.close()

    def close(self) -> None:
        """Revoke the pairing and discard an incomplete result."""
        if self._closed:
            return
        self._closed = True
        webhook.async_unregister(self._hass, self._webhook_id)
        self._receipt_session.cancel()

    async def _handle(
        self,
        _hass: HomeAssistant,
        _webhook_id: str,
        request: web.Request,
    ) -> web.Response:
        key = request.headers.get(_WORKER_HEADER, "")
        if (
            self._closed
            or self._hass.loop.time() >= self._deadline
            or not key.isascii()
            or not compare_digest(self._key, key)
        ):
            return web.Response(status=404)

        if request.method == "GET":
            if self._paired:
                return web.Response(status=409)
            self._paired = True
            return web.json_response(
                {
                    "login_url": self._login_url,
                    "expires_in": max(1, int(self._deadline - self._hass.loop.time())),
                },
                headers={"Cache-Control": "no-store"},
            )

        if not self._paired or self._receipt_session.done():
            return web.Response(status=409)
        if self._checking or self._hass.loop.time() < self._next_check:
            return web.Response(status=429)
        if not 1 <= (request.content_length or 0) <= _MAX_PAYLOAD_BYTES:
            return web.Response(status=400)
        # Core can log the body of an expired webhook at debug level.
        with suppress(InvalidToken, UnicodeDecodeError):
            payload = self._cipher.decrypt(await request.read(), ttl=SESSION_SECONDS)
            if 1 <= len(payload) <= SESSION_MAX_BYTES and all(
                32 <= byte <= 126 for byte in payload
            ):
                return await self._check(payload.decode("ascii"))
        return web.Response(status=400)

    async def _check(self, session: str) -> web.Response:
        if self._closed or self._receipt_session.done():
            return web.Response(status=410)
        if self._checking or self._hass.loop.time() < self._next_check:
            return web.Response(status=429)
        self._checking = True
        self._next_check = self._hass.loop.time() + 2
        try:
            if await self._validate(session):
                if self._closed or self._receipt_session.done():
                    return web.Response(status=410)
                self._receipt_session.set_result(session)
                return web.Response(status=204)
            return web.Response(status=422)
        finally:
            self._checking = False
