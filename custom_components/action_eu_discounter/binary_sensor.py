"""Binary sensor platform for Action.com Non-Food-Discounter alerts and recall warnings."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .compat import get_coordinator
from .coordinator import ActionDataUpdateCoordinator
from .domain.models import UserAlertProfile


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Action.com Non-Food-Discounter binary sensors."""
    coordinator: ActionDataUpdateCoordinator = get_coordinator(hass, entry)
    entities: list[BinarySensorEntity] = [
        ActionRecallAlertBinarySensor(coordinator, entry),
        ActionChangeoverWindowBinarySensor(coordinator, entry),
    ]
    entities.extend(
        ActionUserMatchBinarySensor(coordinator, entry, profile)
        for profile in coordinator.get_user_profiles()
    )
    async_add_entities(entities)


class ActionRecallAlertBinarySensor(
    CoordinatorEntity[ActionDataUpdateCoordinator], BinarySensorEntity
):
    """Turns ON when active product recalls are listed."""

    _attr_has_entity_name = True
    # SAFETY renders an active recall as "Unsafe"; PROBLEM renders it as a warning.
    # _attr_device_class = BinarySensorDeviceClass.SAFETY
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator: ActionDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_recall_alert"
        # self._attr_name = "Product recall active"
        self._attr_translation_key = "recall_alert"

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
        # self._attr_name = "Weekly deal changeover"
        self._attr_translation_key = "deal_changeover"

    @property
    def is_on(self) -> bool:
        return bool(
            self.coordinator.data and self.coordinator.data.deal_period.is_changeover_window
        )


class ActionUserMatchBinarySensor(
    CoordinatorEntity[ActionDataUpdateCoordinator], BinarySensorEntity
):
    """Turns ON when at least one watched keyword/category matched for this profile."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ActionDataUpdateCoordinator,
        entry: ConfigEntry,
        profile: UserAlertProfile,
    ) -> None:
        super().__init__(coordinator)
        self._profile = profile
        self._attr_unique_id = f"{entry.entry_id}_alert_{profile.entity_slug}"
        # self._attr_name = f"Product alert {profile.display_name}"
        self._attr_translation_key = "product_alert"
        self._attr_translation_placeholders = {"profile": profile.display_name}

    @property
    def is_on(self) -> bool:
        if not self.coordinator.data:
            return False
        return bool(self.coordinator.data.user_matches.get(self._profile.profile_id))
