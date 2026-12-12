"""Frontend asset registration shared by setup and config-flow screens."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url

from .const import DOMAIN
from .version import INTEGRATION_VERSION


async def async_register_category_tree(hass) -> None:
    """Make the custom selector available before its first config-flow form."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if not domain_data.get("category_tree_static_path_registered"):
        path = Path(__file__).parent / "frontend" / "category-tree.js"
        url = "/action_eu_discounter/category-tree.js"
        register_paths = getattr(hass.http, "async_register_static_paths", None)
        if register_paths is not None:
            from homeassistant.components.http import StaticPathConfig

            await register_paths([StaticPathConfig(url, str(path), False)])
        elif hasattr(hass.http, "async_register_static_path"):
            await hass.http.async_register_static_path(url, str(path), False)
        else:
            hass.http.register_static_path(url, str(path), False)
        domain_data["category_tree_static_path_registered"] = True

    add_extra_js_url(
        hass,
        f"/action_eu_discounter/category-tree.js?v={INTEGRATION_VERSION}",
    )
