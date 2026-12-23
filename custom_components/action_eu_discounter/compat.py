"""Small Home Assistant API compatibility helpers for older supported cores."""

from __future__ import annotations

from typing import Any

try:
    from homeassistant.helpers.storage import Store
except ModuleNotFoundError:  # Keep parser/config-flow unit tests importable without Core.
    Store = None

from .const import DOMAIN


def get_coordinator(hass: Any, entry: Any) -> Any | None:
    """Return this entry's coordinator across runtime_data API generations."""
    coordinator = getattr(entry, "runtime_data", None)
    if coordinator is not None:
        return coordinator
    return hass.data.get(DOMAIN, {}).get(entry.entry_id)


def set_coordinator(hass: Any, entry: Any, coordinator: Any | None) -> None:
    """Store and clear the coordinator using runtime_data when available."""
    try:
        entry.runtime_data = coordinator
    except (AttributeError, TypeError):
        pass
    domain_data = hass.data.setdefault(DOMAIN, {})
    if coordinator is None:
        domain_data.pop(entry.entry_id, None)
        if not domain_data:
            hass.data.pop(DOMAIN, None)
    else:
        domain_data[entry.entry_id] = coordinator


def create_store(hass: Any, version: int, key: str, *, private: bool = False) -> Any:
    """Create a Store, falling back when older Core versions lack ``private``."""
    store_type = Store
    if store_type is None:
        from homeassistant.helpers.storage import Store as store_type

    if private:
        try:
            return store_type(hass, version, key, private=True)
        except TypeError:
            pass
    return store_type(hass, version, key)


def create_entry_task(hass: Any, entry: Any, coroutine: Any, name: str) -> Any:
    """Schedule an entry-owned task using whichever API the installed Core exposes."""
    create_task = getattr(entry, "async_create_background_task", None)
    if create_task is not None:
        return create_task(hass, coroutine, name)
    try:
        return hass.async_create_task(coroutine, name=name)
    except TypeError:
        return hass.async_create_task(coroutine)


async def async_get_time_zone(name: str) -> Any:
    """Resolve a time zone without blocking the event loop where Core supports it.

    Newer Core releases load zoneinfo data in an executor; older supported releases only
    offer the synchronous lookup, which they use internally as well.
    """
    from homeassistant.util import dt as dt_util

    resolver = getattr(dt_util, "async_get_time_zone", None)
    if resolver is not None:
        return await resolver(name)
    return dt_util.get_time_zone(name)
