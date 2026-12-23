"""Sensor platform for Action.com Non-Food-Discounter."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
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
    """Set up Action.com Non-Food-Discounter sensors."""
    coordinator: ActionDataUpdateCoordinator = get_coordinator(hass, entry)
    entities: list[SensorEntity] = [
        ActionWeeklyDealsSensor(coordinator, entry),
        ActionNewArrivalsSensor(coordinator, entry),
        ActionProductRecallsSensor(coordinator, entry),
        ActionNearestStoreSensor(coordinator, entry),
        ActionApiHealthSensor(coordinator, entry),
    ]
    entities.extend(
        ActionUserMatchesSensor(coordinator, entry, profile)
        for profile in coordinator.get_user_profiles()
    )
    async_add_entities(entities)


class _BaseActionSensor(CoordinatorEntity[ActionDataUpdateCoordinator], SensorEntity):
    """Shared base entity for Action.com Non-Food-Discounter sensors."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ActionDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
        icon: str,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        # self._attr_name = name  # Former hard-coded English entity name.
        self._attr_translation_key = "product_matches" if key.startswith("matches_") else key
        self._attr_icon = icon


class ActionWeeklyDealsSensor(_BaseActionSensor):
    """Reports the count and details of active weekly deals."""

    # The product preview changes with every poll; keep it out of the history database.
    _unrecorded_attributes = frozenset({"items"})

    def __init__(self, coordinator: ActionDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "weekly_deals", "Weekly deals", "mdi:tag-multiple")

    @property
    def native_value(self) -> int:
        if not self.coordinator.data:
            return 0
        return sum(item.deal_week_scope == "current_week" for item in self.coordinator.data.weekly_deals)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.coordinator.data:
            return {}
        period = self.coordinator.data.deal_period
        return {
            "hreflang": self.coordinator.locale.hreflang,
            "week_id": period.week_id,
            "valid_from": period.valid_from.isoformat(),
            "valid_to": period.valid_to.isoformat(),
            "changeover_window": period.is_changeover_window,
            "app_offer_periods": self.coordinator.offer_periods,
            "offer_sources": self.coordinator.offer_sources,
            "items_truncated": len(self.coordinator.data.weekly_deals) > 25,
            "offer_counts_by_week": {scope: sum(item.deal_week_scope == scope for item in self.coordinator.data.weekly_deals)
                                     for scope in ("current_week", "next_week", "week_3", "week_4")},
            "items": [
                {
                    "title": item.title,
                    "article_code": item.article_code,
                    "url": item.url,
                    "scope": item.deal_week_scope,
                    "price": item.price,
                    "regular_price": item.regular_price,
                    "currency": item.currency,
                    "image_url": item.image_url,
                    "valid_from": item.valid_from.isoformat() if item.valid_from else None,
                    "valid_to": item.valid_to.isoformat() if item.valid_to else None,
                }
                for item in self.coordinator.data.weekly_deals[:25]
            ],
        }


class ActionNewArrivalsSensor(_BaseActionSensor):
    """Reports the count and preview of newly listed products."""

    _unrecorded_attributes = frozenset({"items"})

    def __init__(self, coordinator: ActionDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "new_arrivals", "New arrivals", "mdi:sparkles")

    @property
    def native_value(self) -> int:
        if not self.coordinator.data:
            return 0
        return len(self.coordinator.data.new_arrivals)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.coordinator.data:
            return {}
        return {
            "categories_discovered": len(self.coordinator.data.categories),
            "moments_discovered": [m.name for m in self.coordinator.data.moments],
            "items_truncated": len(self.coordinator.data.new_arrivals) > 25,
            "items": [
                {
                    "title": item.title,
                    "article_code": item.article_code,
                    "url": item.url,
                    "price": item.price,
                    "regular_price": item.regular_price,
                    "currency": item.currency,
                    "image_url": item.image_url,
                }
                for item in self.coordinator.data.new_arrivals[:25]
            ],
        }


class ActionProductRecallsSensor(_BaseActionSensor):
    """Reports active product recall notices."""

    def __init__(self, coordinator: ActionDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(
            coordinator, entry, "product_recalls", "Product recalls", "mdi:alert-octagon"
        )

    @property
    def native_value(self) -> int:
        if not self.coordinator.data:
            return 0
        return len(self.coordinator.data.recalls)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.coordinator.data:
            return {}
        return {
            "recalls": [
                {
                    "title": r.title,
                    "article_code": r.article_code,
                    "ean": r.ean,
                    "pdf_url": r.pdf_url,
                }
                for r in self.coordinator.data.recalls
            ]
        }


class ActionNearestStoreSensor(_BaseActionSensor):
    """Reports distance to the closest Action.com store relative to zone.home."""

    _attr_native_unit_of_measurement = "km"

    def __init__(self, coordinator: ActionDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "nearest_store", "Nearest store", "mdi:store-marker")

    @property
    def native_value(self) -> float | None:
        if not self.coordinator.data or not self.coordinator.data.stores:
            return None
        return self.coordinator.data.stores[0].distance_km

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.coordinator.data or not self.coordinator.data.stores:
            return {}
        nearest = self.coordinator.data.stores[0]
        return {
            "name": nearest.name,
            "street": nearest.street,
            "postal_code": nearest.postal_code,
            "city": nearest.city,
            "country_code": nearest.country_code,
            "store_url": nearest.store_url,
            "opening_hours": nearest.opening_hours,
            "details_source": nearest.details_source,
            "attribution": "© OpenStreetMap contributors" if nearest.details_source and "OpenStreetMap" in nearest.details_source else None,
        }


class ActionUserMatchesSensor(_BaseActionSensor):
    """Reports matched new arrivals / weekly deals for a specific user profile."""

    def __init__(
        self,
        coordinator: ActionDataUpdateCoordinator,
        entry: ConfigEntry,
        profile: UserAlertProfile,
    ) -> None:
        super().__init__(
            coordinator,
            entry,
            f"matches_{profile.entity_slug}",
            f"Matches {profile.display_name}",
            "mdi:account-search",
        )
        self._profile = profile
        self._attr_translation_placeholders = {"profile": profile.display_name}

    @property
    def native_value(self) -> int:
        if not self.coordinator.data:
            return 0
        return len(self.coordinator.data.user_matches.get(self._profile.profile_id, []))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.coordinator.data:
            return {}
        matches = self.coordinator.data.user_matches.get(self._profile.profile_id, [])
        return {
            "profile_id": self._profile.profile_id,
            "nickname": self._profile.nickname,
            "person_entity_id": self._profile.person_entity_id,
            "notify_service": self._profile.channel.service if self._profile.channel else None,
            "matches": [
                {
                    "title": m.product.title,
                    "url": m.product.url,
                    "article_code": m.product.article_code,
                    "matched_keywords": list(m.matched_keywords),
                    "matched_category": m.matched_category,
                    "is_weekly_deal": m.product.is_weekly_deal,
                    "is_new": m.product.is_new,
                }
                for m in matches
            ],
        }


class ActionApiHealthSensor(_BaseActionSensor):
    """Reports when the Action.com storefront was last successfully queried.

    The sensor state is the ISO-8601 timestamp of the last successful fetch; its attributes
    expose the last failure reason and the consecutive-failure counter so users (and the
    API Validation GitHub workflow) can see at a glance whether action.com's structure has
    drifted. ``None`` is reported until the first successful update completes.
    """

    _attr_icon = "mdi:cloud-check-outline"
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: ActionDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(
            coordinator, entry, "api_health", "API health", "mdi:cloud-check-outline"
        )

    @property
    def native_value(self) -> str | None:
        last = self.coordinator.last_successful_fetch
        return last.isoformat() if last else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "hreflang": self.coordinator.locale.hreflang,
            "consecutive_failures": self.coordinator.consecutive_failures,
            "last_failure_reason": self.coordinator.last_failure_reason,
            "healthy": self.coordinator.consecutive_failures == 0
            and self.coordinator.last_successful_fetch is not None,
        }
