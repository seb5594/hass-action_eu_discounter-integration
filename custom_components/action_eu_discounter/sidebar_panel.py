"""Lifecycle helpers for the Action.com Home Assistant sidebar panel."""

from __future__ import annotations

import logging

from homeassistant.components.frontend import (
    async_register_built_in_panel,
    async_remove_panel,
)

from .compat import get_coordinator
from .const import CONF_ENABLE_SIDEBAR_PANEL, DOMAIN
from .version import INTEGRATION_VERSION

_LOGGER = logging.getLogger(__name__)

PANEL_URL = "action-eu-discounter"
# Custom elements cannot be redefined in a running browser session. Include
# the integration version in the tag so an updated panel cannot keep using an
# older class that was registered before the HACS update.
PANEL_NAME = f"action-com-panel-{INTEGRATION_VERSION.replace('.', '-')}"
PANEL_MODULE_URL = f"/action_eu_discounter/panel.js?v={INTEGRATION_VERSION}"


def _is_panel_enabled(entry) -> bool:
    """Keep existing entries enabled unless the user explicitly disables it."""
    entry_data = getattr(entry, "data", {}) or {}
    configured = entry.options.get(
        CONF_ENABLE_SIDEBAR_PANEL,
        entry_data.get(CONF_ENABLE_SIDEBAR_PANEL, True),
    )
    return configured is not False


def async_update_sidebar_panel(hass) -> None:
    """Show one aggregated panel while at least one enabled entry is loaded."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    enabled = any(
        _is_panel_enabled(entry) and get_coordinator(hass, entry) is not None
        for entry in hass.config_entries.async_entries(DOMAIN)
    )
    registered = bool(domain_data.get("sidebar_panel_registered"))
    if enabled:
        _LOGGER.info(
            "Registering Action.com sidebar panel: element=%s module=%s",
            PANEL_NAME,
            PANEL_MODULE_URL,
        )
        async_register_built_in_panel(
            hass,
            "custom",
            sidebar_title="Action.com",
            sidebar_icon="mdi:storefront-outline",
            frontend_url_path=PANEL_URL,
            config={
                "_panel_custom": {
                    "name": PANEL_NAME,
                    "module_url": PANEL_MODULE_URL,
                    "embed_iframe": False,
                    "trust_external": False,
                }
            },
            require_admin=True,
            update=registered,
        )
        domain_data["sidebar_panel_registered"] = True
    elif registered:
        async_remove_panel(hass, PANEL_URL, warn_if_unknown=False)
        domain_data["sidebar_panel_registered"] = False
