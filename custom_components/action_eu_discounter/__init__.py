"""The Action.com Non-Food-Discounter integration."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store

from .const import DOMAIN, PLATFORMS
from .coordinator import ActionDataUpdateCoordinator
from .domain.services import render_match_digest
from .services import async_dispatch_product_alert, async_register_services
from .store_zones import async_remove_store_zones, async_setup_store_zones

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)


async def async_setup(hass, config):
    """Serve the integration's dependency-free dashboard cards."""
    path = Path(__file__).parent / "frontend" / "action-cards.js"
    await hass.http.async_register_static_paths([
        StaticPathConfig("/action_eu_discounter/cards.js", str(path), False)
    ])
    # Register the module for every frontend, including storage and YAML dashboards.
    # One module registers both custom cards; no dashboard or resource file is modified.
    add_extra_js_url(hass, "/action_eu_discounter/cards.js")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Action.com Non-Food-Discounter from a config entry."""
    try:
        return await _async_setup_entry(hass, entry)
    except Exception:
        _LOGGER.exception(
            "Unexpected setup failure for Action.com config entry %s (%s)",
            entry.title,
            entry.entry_id,
        )
        raise


async def _async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Initialize an Action.com config entry and its Home Assistant platforms."""
    coordinator = ActionDataUpdateCoordinator(hass, entry)
    # Store the coordinator and register the lifecycle listener before the first
    # network request. A failed initial request must not leave the entry without
    # unload/reload support (or without runtime data for its entities).
    # ``supports_unload`` is normally detected by Home Assistant before this
    # function runs. Older cores can retain a stale ``False`` value after a
    # failed setup, so make the capability explicit once the component is active.
    entry.supports_unload = True
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    # Keep the setup order from the last known working .05.9 release: complete
    # the first refresh before forwarding platforms, so platform setup sees the
    # coordinator's initial snapshot.
    initial_refresh_failed = False
    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryNotReady as err:
        # A temporary upstream outage should not prevent entities and services
        # from being created. Retry after setup without blocking the flow again.
        initial_refresh_failed = True
        _LOGGER.warning(
            "Initial Action.com refresh failed; keeping the entry loaded and "
            "retrying in the background: %s",
            err,
        )

    async_register_services(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await async_setup_store_zones(hass, entry, coordinator)
    await _setup_product_alerts(hass, entry, coordinator)
    if initial_refresh_failed:
        # Avoid waiting for the regular polling interval after a transient
        # startup outage. The coordinator debouncer prevents a request storm.
        entry.async_create_background_task(
            hass,
            coordinator.async_request_refresh(),
            "Action.com initial refresh retry",
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    other_loaded_entries = any(
        candidate.entry_id != entry.entry_id
        and getattr(candidate, "runtime_data", None) is not None
        for candidate in hass.config_entries.async_entries(DOMAIN)
    )
    if unload_ok and not other_loaded_entries:
        for service in (
            "receipt_search",
            "refresh_data",
            "notify_profile",
            "receipt_list",
            "receipt_detail",
            "receipt_original",
            "weekly_deals_list",
        ):
            hass.services.async_remove(DOMAIN, service)
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove only the native zones created by this integration entry."""
    await async_remove_store_zones(hass, entry)
    await Store(hass, 1, f"{DOMAIN}.oauth.{entry.entry_id}", private=True).async_remove()


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def _setup_product_alerts(hass, entry, coordinator):
    """Send new matches once across refreshes and restarts for explicitly opted-in profiles."""
    store = Store(hass, 1, f"{DOMAIN}.alerts.{entry.entry_id}")
    sent = await store.async_load() or {}
    lock = asyncio.Lock()

    async def dispatch():
        async with lock:
            if not coordinator.last_update_success or not coordinator.data:
                return
            for profile in coordinator.get_user_profiles():
                if not profile.auto_notify:
                    continue
                matches = coordinator.data.user_matches.get(profile.profile_id, [])
                previous = set(sent.get(profile.profile_id, []))
                def key(match):
                    product = match.product
                    return "|".join((product.article_code or product.url,
                        product.deal_week_scope if product.is_weekly_deal else "new",
                        str(product.valid_from or (coordinator.data.deal_period.valid_from
                            if product.is_weekly_deal else ""))))
                fresh = [match for match in matches if key(match) not in previous]
                if fresh:
                    try:
                        await async_dispatch_product_alert(hass, profile, render_match_digest(
                            profile, fresh, locale_country_name=coordinator.locale.country_name))
                    except Exception:
                        _LOGGER.exception(
                            "Product alert delivery failed for %s", profile.profile_id
                        )
                        continue
                sent[profile.profile_id] = sorted({key(match) for match in matches})
            await store.async_save(sent)

    def schedule():
        entry.async_create_background_task(hass, dispatch(), "Action.com product alerts")

    entry.async_on_unload(coordinator.async_add_listener(schedule))
    schedule()
