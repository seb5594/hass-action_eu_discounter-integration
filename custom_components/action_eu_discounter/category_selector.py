"""Selector registration for the Action category tree in HA config flows."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.helpers.selector import SELECTORS, Selector

from .version import INTEGRATION_VERSION

_SELECTOR_TYPE = f"action-category-tree-{INTEGRATION_VERSION.replace('.', '-')}"

_OPTION_SCHEMA = vol.Schema(
    {
        vol.Required("value"): str,
        vol.Required("label"): str,
        vol.Optional("parent"): str,
    }
)


@SELECTORS.register(_SELECTOR_TYPE)
class ActionCategoryTreeSelector(Selector[dict[str, Any]]):
    """Render categories as one expandable, scrollable checkbox tree."""

    selector_type = _SELECTOR_TYPE
    CONFIG_SCHEMA = vol.Schema(
        {vol.Required("options"): [_OPTION_SCHEMA]}
    )

    def __call__(self, data: Any) -> list[str]:
        """Validate selected category slugs submitted by the frontend."""
        if not isinstance(data, list):
            raise vol.Invalid("Value should be a list")
        available = {option["value"] for option in self.config["options"]}
        selected: list[str] = []
        for value in data:
            if not isinstance(value, str) or value not in available:
                raise vol.Invalid("Unknown category")
            if value not in selected:
                selected.append(value)
        return selected
