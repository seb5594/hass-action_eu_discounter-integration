"""Synchronize nearby stores into Home Assistant's native zone collection.

The zones are active (they change ``person`` states and fire zone triggers), so the
synchronization only runs after the user opted in via the settings step. Turning the
option off again removes the zones this integration created and nobody edited since.
"""

from __future__ import annotations

import asyncio
import logging

from .compat import create_entry_task, create_store
from .const import CONF_ENABLE_STORE_ZONES, DEFAULT_ENABLE_STORE_ZONES, DOMAIN
from .domain.store_zones import is_owned_zone, zone_spec, zones_enabled

_LOGGER = logging.getLogger(__name__)


def is_store_zones_enabled(entry) -> bool:
    """Return whether the user opted in to native store zones for this entry."""
    return zones_enabled(
        entry.options,
        getattr(entry, "data", {}) or {},
        key=CONF_ENABLE_STORE_ZONES,
        default=DEFAULT_ENABLE_STORE_ZONES,
    )


def _collection(hass):
    """Support the zone storage API in older and newer Home Assistant releases."""
    # Imported lazily: the config flow only needs ``is_store_zones_enabled`` and must
    # stay importable without loading the zone component.
    from homeassistant.components import zone

    key = getattr(zone, "DATA_ZONE", None)
    if key is not None:
        data = hass.data.get(key)
        if data is not None:
            return data.storage_collection
    key = getattr(zone, "DATA_ZONE_STORAGE_COLLECTION", None)
    return hass.data.get(key) if key is not None else None


def _store(hass, entry):
    return create_store(hass, 1, f"{DOMAIN}.store_zones.{entry.entry_id}")


async def async_setup_store_zones(hass, entry, coordinator):
    """Create or update owned zones when enabled; clean them up when disabled."""
    if not is_store_zones_enabled(entry):
        # Also covers installs from before the opt-in existed: their zones go away.
        await async_remove_store_zones(hass, entry)
        return
    collection = _collection(hass)
    if collection is None:
        _LOGGER.warning("Native zone collection is unavailable; geolocation markers remain active")
        return
    storage = _store(hass, entry)
    owned = await storage.async_load() or {}
    lock = asyncio.Lock()

    async def sync():
        async with lock:
            if not coordinator.last_update_success or not coordinator.data:
                return
            try:
                desired = {s.store_id: spec for s in coordinator.data.stores
                           if (spec := zone_spec(s)) is not None}
                # An empty upstream response must not erase previously discovered stores.
                if not desired:
                    return
                existing = {item["id"]: item for item in collection.async_items()}
                for store_id, record in list(owned.items()):
                    item = existing.get(record["id"])
                    if not is_owned_zone(item, record["spec"]):
                        # Never modify a user-edited or independently recreated zone.
                        owned.pop(store_id)
                        await storage.async_save(owned)
                        continue
                    if store_id not in desired:
                        await collection.async_delete_item(record["id"])
                        owned.pop(store_id)
                        await storage.async_save(owned)
                for store_id, spec in desired.items():
                    record = owned.get(store_id)
                    if record is None:
                        item = await collection.async_create_item(spec)
                        owned[store_id] = {"id": item["id"], "spec": spec}
                        await storage.async_save(owned)
                    elif record["spec"] != spec:
                        await collection.async_update_item(record["id"], spec)
                        owned[store_id] = {"id": record["id"], "spec": spec}
                        await storage.async_save(owned)
            except Exception:
                _LOGGER.exception("Could not synchronize Action.com store zones")

    def schedule():
        create_entry_task(hass, entry, sync(), "Synchronize Action.com store zones")

    entry.async_on_unload(coordinator.async_add_listener(schedule))
    await sync()


async def async_remove_store_zones(hass, entry):
    """Remove our unmodified zones (opt-out or uninstall), leaving user zones untouched."""
    collection = _collection(hass)
    if collection is None:
        return
    storage = _store(hass, entry)
    owned = await storage.async_load()
    if not owned:
        return
    existing = {item["id"]: item for item in collection.async_items()}
    for record in owned.values():
        if is_owned_zone(existing.get(record["id"]), record["spec"]):
            try:
                await collection.async_delete_item(record["id"])
            except Exception:
                _LOGGER.exception("Could not remove Action.com store zone %s", record["id"])
    await storage.async_remove()
