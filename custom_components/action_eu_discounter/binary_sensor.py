"""Binary sensor platform for Action Discounter alerts and recall warnings."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import ActionDataUpdateCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Action Discounter binary sensors."""
    coordinator: ActionDataUpdateCoordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = [
        ActionRecallAlertBinarySensor(coordinator, entry),
        ActionChangeoverWindowBinarySensor(coordinator, entry),
    ]
    for profile in coordinator.get_user_profiles():
        entities.append(
            ActionUserMatchBinarySensor(coordinator, entry, profile.person_entity_id)
        )
    async_add_entities(entities)


class ActionRecallAlertBinarySensor(
    CoordinatorEntity[ActionDataUpdateCoordinator], BinarySensorEntity
):
    """Turns ON when active product recalls are listed."""

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, coordinator: ActionDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_recall_alert"
        self._attr_name = "Product recall active"

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data and self.coordinator.data.recalls)


class ActionChangeoverWindowBinarySensor(
    CoordinatorEntity[ActionDataUpdateCoordinator], BinarySensorEntity
):
    """Turns ON during Tuesday >= 19:30 weekly deal changeover window."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ActionDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_deal_changeover"
        self._attr_name = "Weekly deal changeover"

    @property
    def is_on(self) -> bool:
        return bool(
            self.coordinator.data and self.coordinator.data.deal_period.is_changeover_window
        )


class ActionUserMatchBinarySensor(
    CoordinatorEntity[ActionDataUpdateCoordinator], BinarySensorEntity
):
    """Turns ON when at least one watched keyword/category matched for a person."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ActionDataUpdateCoordinator,
        entry: ConfigEntry,
        person_entity_id: str,
    ) -> None:
        super().__init__(coordinator)
        slug = person_entity_id.replace(".", "_")
        self._person_entity_id = person_entity_id
        self._attr_unique_id = f"{entry.entry_id}_alert_{slug}"
        self._attr_name = f"Alert {person_entity_id}"

    @property
    def is_on(self) -> bool:
        if not self.coordinator.data:
            return False
        return bool(self.coordinator.data.user_matches.get(self._person_entity_id))
