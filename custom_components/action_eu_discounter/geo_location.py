"""Geo-location platform plotting nearest Action.com stores on the Home Assistant Map."""

from __future__ import annotations

from typing import Any

from homeassistant.components.geo_location import GeolocationEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .compat import create_entry_task, get_coordinator
from .const import DOMAIN
from .coordinator import ActionDataUpdateCoordinator
from .domain.models import StoreLocation


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Action.com store map markers from a config entry."""
    coordinator: ActionDataUpdateCoordinator = get_coordinator(hass, entry)
    known: dict[str, ActionStoreGeoLocation] = {}

    @callback
    def sync_entities() -> None:
        """Add newly nearby stores and remove stale map markers after successful updates."""
        if not coordinator.last_update_success or not coordinator.data:
            return
        stores = {store.store_id: store for store in coordinator.data.stores}
        new_entities = []
        for store_id, store in stores.items():
            if store_id not in known:
                entity = ActionStoreGeoLocation(coordinator, entry, store)
                known[store_id] = entity
                new_entities.append(entity)
        if new_entities:
            async_add_entities(new_entities)
        for store_id in set(known) - stores.keys():
            entity = known.pop(store_id)
            if entity.hass is not None:
                create_entry_task(
                    hass, entry, entity.async_remove(force_remove=True),
                    f"Remove Action.com store {store_id}",
                )

    entry.async_on_unload(coordinator.async_add_listener(sync_entities))
    sync_entities()


class ActionStoreGeoLocation(
    CoordinatorEntity[ActionDataUpdateCoordinator], GeolocationEvent
):
    """Represents a nearby Action.com store marker on the Home Assistant Map."""

    _attr_has_entity_name = True
    _attr_unit_of_measurement = UnitOfLength.KILOMETERS
    _attr_icon = "mdi:store"

    def __init__(
        self,
        coordinator: ActionDataUpdateCoordinator,
        entry: ConfigEntry,
        store: StoreLocation,
    ) -> None:
        super().__init__(coordinator)
        self._store_id = store.store_id
        self._attr_unique_id = f"{entry.entry_id}_store_{store.store_id}"
        # The coordinate dataset has no city/name, so fall back to the store id label.
        location_label = store.city or store.name or f"Store {store.store_id}"
        self._attr_name = f"Action.com {location_label}"

    def _current_store(self) -> StoreLocation | None:
        if not self.coordinator.data:
            return None
        for store in self.coordinator.data.stores:
            if store.store_id == self._store_id:
                return store
        return None

    @property
    def available(self) -> bool:
        return super().available and self._current_store() is not None

    @property
    def name(self) -> str:
        store = self._current_store()
        if store:
            return f"Action.com {store.city or store.name.removeprefix('Action.com ').removeprefix('Action ').strip() or self._store_id}"
        return self._attr_name

    @property
    def source(self) -> str:
        return DOMAIN

    @property
    def distance(self) -> float | None:
        store = self._current_store()
        return store.distance_km if store else None

    @property
    def latitude(self) -> float | None:
        store = self._current_store()
        return round(store.latitude, 5) if store else None

    @property
    def longitude(self) -> float | None:
        store = self._current_store()
        return round(store.longitude, 5) if store else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        store = self._current_store()
        if not store:
            return {}
        return {
            "store_id": store.store_id,
            "street": store.street,
            "postal_code": store.postal_code,
            "city": store.city,
            "country_code": store.country_code,
            "store_url": store.store_url,
            "opening_hours": store.opening_hours,
            "details_source": store.details_source,
            "attribution": "© OpenStreetMap contributors" if store.details_source and "OpenStreetMap" in store.details_source else None,
            "directions_url": (
                f"https://www.google.com/maps/dir/?api=1&destination="
                f"{round(store.latitude, 5)},{round(store.longitude, 5)}"
            ),
        }
