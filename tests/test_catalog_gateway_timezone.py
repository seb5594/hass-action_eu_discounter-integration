"""Verify app-preview date handling uses Home Assistant's async time-zone helper."""

from __future__ import annotations

import asyncio
from datetime import date, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

pytest.importorskip("homeassistant")

from custom_components.action_eu_discounter.infrastructure import catalog_gateway
from custom_components.action_eu_discounter.infrastructure.locale_registry import get_locale


def test_next_week_preview_resolves_timezone_asynchronously(monkeypatch):
    async def run():
        time_zone = timezone(timedelta(hours=1), name="Europe/Berlin")
        resolve_time_zone = AsyncMock(return_value=time_zone)
        # Older supported Core releases have no async resolver; the test provides one.
        monkeypatch.setattr(
            catalog_gateway.dt_util,
            "async_get_time_zone",
            resolve_time_zone,
            raising=False,
        )
        period = SimpleNamespace(valid_from=date(2026, 12, 14))
        compute_period = Mock(return_value=period)
        parse_preview = Mock(return_value=["preview product"])
        monkeypatch.setattr(catalog_gateway, "compute_weekly_deal_window", compute_period)
        monkeypatch.setattr(catalog_gateway, "parse_dated_preview", parse_preview)

        http = SimpleNamespace(get_text=AsyncMock(return_value="preview HTML"))
        gateway = catalog_gateway.ActionWebCatalogGateway(http)
        gateway._ensure_endpoints = AsyncMock(
            return_value=SimpleNamespace(preview_url="https://www.action.com/de-de/app/")
        )

        locale = get_locale("de-de")
        result = await gateway._fetch_next_week_deals_app_branch(locale)

        assert result == ["preview product"]
        resolve_time_zone.assert_awaited_once_with("Europe/Berlin")
        now = compute_period.call_args.args[0]
        assert now.tzinfo is time_zone
        parse_preview.assert_called_once_with(locale, "preview HTML", period.valid_from)

    asyncio.run(run())
