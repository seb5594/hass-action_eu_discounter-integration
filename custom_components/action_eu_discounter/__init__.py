"""The Action.com Non-Food-Discounter integration."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .compat import create_entry_task, create_store, get_coordinator, set_coordinator
from .const import DOMAIN, PLATFORMS
from .coordinator import ActionDataUpdateCoordinator
from .domain.services import render_match_digest
from .frontend_assets import async_register_category_tree
from .infrastructure.receipt_archive import ReceiptArchive
from .panel_api import async_register_panel_api
from .services import async_dispatch_product_alert, async_register_services
from .sidebar_panel import async_update_sidebar_panel
from .store_zones import async_remove_store_zones, async_setup_store_zones
from .version import INTEGRATION_VERSION

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)


async def async_setup(hass, config):
    """Serve the integration's dependency-free dashboard cards."""
    frontend = Path(__file__).parent / "frontend"
    static_paths = (
        ("/action_eu_discounter/cards.js", frontend / "action-cards.js"),
        ("/action_eu_discounter/panel.js", frontend / "action-panel.js"),
        ("/action_eu_discounter/brand/icon.png", Path(__file__).parent / "brand" / "icon.png"),
    )
    register_paths = getattr(hass.http, "async_register_static_paths", None)
    if register_paths is not None:
        from homeassistant.components.http import StaticPathConfig

        await register_paths([
            StaticPathConfig(url, str(path), False) for url, path in static_paths
        ])
    elif hasattr(hass.http, "async_register_static_path"):
        for url, path in static_paths:
            await hass.http.async_register_static_path(url, str(path), False)
    else:
        # Home Assistant Core 2023.12 exposes the synchronous registration API.
        for url, path in static_paths:
            hass.http.register_static_path(url, str(path), False)
    # Register the module for every frontend, including storage and YAML dashboards.
    # One module registers both custom cards; no dashboard or resource file is modified.
    # HA caches dynamically imported modules aggressively. Version both URLs so
    # a frontend update cannot keep running the previous panel/card code.
    cards_url = f"/action_eu_discounter/cards.js?v={INTEGRATION_VERSION}"
    add_extra_js_url(hass, cards_url)
    await async_register_category_tree(hass)
    async_register_panel_api(hass)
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
    if hasattr(entry, "supports_unload"):
        entry.supports_unload = True
    set_coordinator(hass, entry, coordinator)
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
    async_update_sidebar_panel(hass)
    if initial_refresh_failed:
        # Avoid waiting for the regular polling interval after a transient
        # startup outage. The coordinator debouncer prevents a request storm.
        create_entry_task(
            hass,
            entry,
            coordinator.async_request_refresh(),
            "Action.com initial refresh retry",
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    other_loaded_entries = any(
        candidate.entry_id != entry.entry_id
        and get_coordinator(hass, candidate) is not None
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
    if unload_ok:
        set_coordinator(hass, entry, None)
        async_update_sidebar_panel(hass)
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove entry-owned zones, credentials, and its individual receipt archive."""
    await async_remove_store_zones(hass, entry)
    await create_store(hass, 1, f"{DOMAIN}.oauth.{entry.entry_id}", private=True).async_remove()
    await create_store(
        hass, 1, f"{DOMAIN}.credentials.{entry.unique_id or entry.entry_id}", private=True
    ).async_remove()
    await ReceiptArchive(hass, entry.entry_id).async_delete()


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def _setup_product_alerts(hass, entry, coordinator):
    """Send new matches once across refreshes and restarts for explicitly opted-in profiles."""
    store = create_store(hass, 1, f"{DOMAIN}.alerts.{entry.entry_id}")
    sent = await store.async_load() or {}
    lock = asyncio.Lock()
    reported_failures: dict[str, str] = {}

    async def dispatch():
        async with lock:
            if not coordinator.last_update_success or not coordinator.data:
                return
            for profile in coordinator.get_user_profiles():
                if not profile.enabled or not profile.auto_notify:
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
                    except Exception as err:
                        error_text = str(err)
                        if reported_failures.get(profile.profile_id) != error_text:
                            route = (
                                "notification_actions"
                                if profile.notification_actions
                                else "configured_service"
                                if profile.channel
                                else "person_companion"
                                if profile.person_entity_id
                                else "unconfigured"
                            )
                            if isinstance(err, HomeAssistantError):
                                _LOGGER.warning(
                                    "Product alert delivery failed for profile %s via %s: %s",
                                    profile.profile_id,
                                    route,
                                    err,
                                )
                            else:
                                _LOGGER.exception(
                                    "Product alert delivery failed for profile %s via %s",
                                    profile.profile_id,
                                    route,
                                )
                            reported_failures[profile.profile_id] = error_text
                        continue
                    reported_failures.pop(profile.profile_id, None)
                sent[profile.profile_id] = sorted({key(match) for match in matches})
            await store.async_save(sent)

    def schedule():
        create_entry_task(hass, entry, dispatch(), "Action.com product alerts")

    entry.async_on_unload(coordinator.async_add_listener(schedule))
    schedule()
