"""Action.com refresh-cookie handling follows the refresh routes in its web client."""

from __future__ import annotations

import asyncio
import importlib.util
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.action_eu_discounter.infrastructure.http_client import ActionHttpClient


class _Headers(dict):
    def getall(self, name, default=None):
        return self.get(name, default or [])


class _Response:
    def __init__(self, status=204, set_cookie=None):
        self.status = status
        self.headers = _Headers({"Set-Cookie": set_cookie or []})

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    def raise_for_status(self):
        if self.status >= 400:
            raise RuntimeError(f"HTTP {self.status}")


class _Session:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response


def test_oidc_refresh_rotates_only_receipt_session_cookies():
    async def run():
        session = _Session(_Response(set_cookie=[
            "accessToken=new-access; Path=/; Secure",
            "refreshToken=new-refresh; Path=/; Secure",
            "oldCookie=; Max-Age=0; Path=/",
        ]))
        client = ActionHttpClient(session)
        client.set_cookie_header(
            "tokensId=token-id; oidcMigration=true; accessToken=old-access; "
            "refreshToken=old-refresh; keep=this; oldCookie=stale"
        )

        rotated = await client.refresh_auth_cookie("de-de")

        assert session.calls[0][0] == "https://www.action.com/api/auth/oidc/refresh"
        assert rotated is not None
        assert "accessToken=new-access" in rotated
        assert "refreshToken=new-refresh" in rotated
        assert "keep=this" in rotated
        assert "oldCookie=" not in rotated

    asyncio.run(run())


def test_legacy_refresh_route_and_unrefreshable_cookie():
    async def run():
        session = _Session(_Response())
        client = ActionHttpClient(session)
        client.set_cookie_header("tokensId=legacy-id; refreshToken=legacy-refresh")
        assert await client.refresh_auth_cookie("de-de") is not None
        assert session.calls[0][0] == "https://www.action.com/api/auth/refresh"

        client.set_cookie_header("session=not-refreshable")
        assert await client.refresh_auth_cookie("de-de") is None
        assert len(session.calls) == 1

    asyncio.run(run())


def test_invalid_refresh_session_falls_back_to_relogin():
    async def run():
        session = _Session(_Response(status=401))
        client = ActionHttpClient(session)
        client.set_cookie_header("tokensId=expired; refreshToken=expired")
        assert await client.refresh_auth_cookie("de-de") is None

    asyncio.run(run())


def test_coordinator_relogs_in_with_persisted_credentials_after_restart(monkeypatch):
    try:
        ha_spec = importlib.util.find_spec("homeassistant")
    except ValueError:
        ha_spec = None
    if ha_spec is None:
        pytest.skip("Coordinator startup test requires Home Assistant Core")

    from custom_components.action_eu_discounter.const import CONF_HREFLANG
    from custom_components.action_eu_discounter.coordinator import (
        ActionDataUpdateCoordinator,
    )
    from custom_components.action_eu_discounter.infrastructure.direct_login import (
        DirectLoginClient,
        DirectLoginResult,
    )

    async def run():
        hass = SimpleNamespace(
            config_entries=SimpleNamespace(async_update_entry=Mock())
        )
        entry = SimpleNamespace(
            entry_id="entry-id",
            unique_id="action_eu_discounter_de-de",
            data={CONF_HREFLANG: "de-de", "session_cookie": "expired=session"},
            options={},
        )
        coordinator = object.__new__(ActionDataUpdateCoordinator)
        coordinator.hass = hass
        coordinator.config_entry = entry
        coordinator._oauth_token = None
        coordinator._oauth_storage = SimpleNamespace(async_remove=AsyncMock())
        coordinator._credential_storage = SimpleNamespace(
            async_load=AsyncMock(return_value={
                "username": "user@example.com",
                "password": "stored-password",
            }),
            async_save=AsyncMock(),
        )
        coordinator._oauth_session = object()
        coordinator._auth_gateway = SimpleNamespace(
            refresh_session_cookie=AsyncMock(return_value=None),
            authenticate=AsyncMock(side_effect=[False, True]),
            clear_authentication=Mock(),
        )

        login = AsyncMock(return_value=DirectLoginResult(
            cookie_header="session=fresh", account_label="user@example.com"
        ))
        monkeypatch.setattr(DirectLoginClient, "login", login)

        await coordinator._async_initialize_auth()

        coordinator._auth_gateway.refresh_session_cookie.assert_awaited_once()
        assert login.await_args.args == (
            "user@example.com", "stored-password", "de-de"
        )
        hass.config_entries.async_update_entry.assert_not_called()
        coordinator._credential_storage.async_save.assert_awaited_once_with({
            "username": "user@example.com",
            "password": "stored-password",
            "session_cookie": "session=fresh",
        })

    asyncio.run(run())


def test_rotated_cookie_is_saved_without_triggering_entry_reload():
    try:
        ha_spec = importlib.util.find_spec("homeassistant")
    except ValueError:
        ha_spec = None
    if ha_spec is None:
        pytest.skip("Coordinator startup test requires Home Assistant Core")

    from custom_components.action_eu_discounter.const import CONF_HREFLANG
    from custom_components.action_eu_discounter.coordinator import (
        ActionDataUpdateCoordinator,
    )

    async def run():
        hass = SimpleNamespace(
            config_entries=SimpleNamespace(async_update_entry=Mock())
        )
        entry = SimpleNamespace(
            entry_id="entry-id",
            unique_id="action_eu_discounter_de-de",
            data={CONF_HREFLANG: "de-de", "session_cookie": "session=old"},
            options={},
        )
        coordinator = object.__new__(ActionDataUpdateCoordinator)
        coordinator.hass = hass
        coordinator.config_entry = entry
        coordinator._oauth_token = None
        coordinator._oauth_storage = SimpleNamespace(async_remove=AsyncMock())
        coordinator._credential_storage = SimpleNamespace(
            async_load=AsyncMock(return_value={}),
            async_save=AsyncMock(),
        )
        coordinator._auth_gateway = SimpleNamespace(
            refresh_session_cookie=AsyncMock(return_value="session=rotated"),
            authenticate=AsyncMock(return_value=True),
        )
        coordinator._oauth_session = object()

        await coordinator._async_initialize_auth()

        coordinator._auth_gateway.authenticate.assert_awaited_once_with(
            coordinator.locale, None, None, "session=rotated"
        )
        coordinator._credential_storage.async_save.assert_awaited_once_with(
            {"session_cookie": "session=rotated"}
        )
        hass.config_entries.async_update_entry.assert_not_called()

    asyncio.run(run())


def test_explicit_options_cookie_overrides_stale_private_cookie(monkeypatch):
    try:
        ha_spec = importlib.util.find_spec("homeassistant")
    except ValueError:
        ha_spec = None
    if ha_spec is None:
        pytest.skip("Coordinator startup test requires Home Assistant Core")

    from custom_components.action_eu_discounter.coordinator import (
        ActionDataUpdateCoordinator,
    )

    async def run():
        entry = SimpleNamespace(
            entry_id="entry-id",
            unique_id="account-id",
            data={"hreflang": "de-de", "session_cookie": "old-entry=session"},
            options={"session_cookie": "fresh-options=session", "username": "new@example.com"},
        )
        coordinator = object.__new__(ActionDataUpdateCoordinator)
        coordinator.hass = SimpleNamespace()
        coordinator.config_entry = entry
        coordinator._oauth_token = None
        coordinator._oauth_storage = SimpleNamespace(async_remove=AsyncMock())
        coordinator._credential_storage = SimpleNamespace(
            async_load=AsyncMock(return_value={
                "username": "old@example.com",
                "session_cookie": "stale-private=session",
            }),
            async_save=AsyncMock(),
        )
        coordinator._save_session_cookie = AsyncMock()
        coordinator._auth_gateway = SimpleNamespace(
            refresh_session_cookie=AsyncMock(return_value=None),
            authenticate=AsyncMock(return_value=True),
            clear_authentication=Mock(),
        )

        await coordinator._async_initialize_auth()

        coordinator._auth_gateway.refresh_session_cookie.assert_awaited_once_with(
            coordinator.locale, "fresh-options=session"
        )
        coordinator._auth_gateway.authenticate.assert_awaited_once_with(
            coordinator.locale, "new@example.com", None, "fresh-options=session"
        )

    asyncio.run(run())
