"""Tests for Home Assistant API fallbacks used by older Core releases."""

from __future__ import annotations

import asyncio
import importlib.util
from types import SimpleNamespace

import pytest

try:
    _ha_spec = importlib.util.find_spec("homeassistant")
except ValueError:
    _ha_spec = None
if _ha_spec is None:
    pytest.skip("Home Assistant is installed only in the compatibility job", allow_module_level=True)

from custom_components.action_eu_discounter import compat


def test_coordinator_uses_runtime_data_when_present():
    coordinator = object()
    hass = SimpleNamespace(data={})
    entry = SimpleNamespace(entry_id="entry", runtime_data=coordinator)

    assert compat.get_coordinator(hass, entry) is coordinator


def test_coordinator_falls_back_to_hass_data_and_clears():
    coordinator = object()
    hass = SimpleNamespace(data={"action_eu_discounter": {"entry": coordinator}})

    class OlderEntry:
        __slots__ = ("entry_id",)

        def __init__(self):
            self.entry_id = "entry"

    entry = OlderEntry()
    assert compat.get_coordinator(hass, entry) is coordinator

    compat.set_coordinator(hass, entry, None)

    assert compat.get_coordinator(hass, entry) is None
    assert "action_eu_discounter" not in hass.data


def test_entry_background_task_falls_back_to_hass_task():
    scheduled = []
    hass = SimpleNamespace(
        async_create_task=lambda coroutine, name=None: scheduled.append((coroutine, name))
    )
    entry = SimpleNamespace()
    coroutine = object()

    compat.create_entry_task(hass, entry, coroutine, "compat task")

    assert scheduled == [(coroutine, "compat task")]


def test_private_store_falls_back_if_core_lacks_private_argument(monkeypatch):
    calls = []

    class OlderStore:
        def __init__(self, hass, version, key):
            calls.append((hass, version, key))

    monkeypatch.setattr(compat, "Store", OlderStore)
    hass = object()

    compat.create_store(hass, 1, "credentials", private=True)

    assert calls == [(hass, 1, "credentials")]


def test_time_zone_lookup_works_without_the_async_resolver(monkeypatch):
    from homeassistant.util import dt as dt_util

    monkeypatch.delattr(dt_util, "async_get_time_zone", raising=False)
    zone = asyncio.run(compat.async_get_time_zone("Europe/Berlin"))
    assert str(zone) == "Europe/Berlin"
