"""Pure helpers for native store zone synchronization."""

from __future__ import annotations

import math
from collections.abc import Mapping


def zone_spec(store):
    """Return a stable, validated zone configuration for a known store."""
    if not (math.isfinite(store.latitude) and math.isfinite(store.longitude)
            and -90 <= store.latitude <= 90 and -180 <= store.longitude <= 180):
        return None
    if store.latitude == 0 and store.longitude == 0:
        return None
    location = " ".join(part for part in (store.city, store.street) if part)
    label = location or store.name.removeprefix("Action.com ").removeprefix("Action ").strip() or store.store_id
    return {
        "name": f"Action.com {label} ({store.store_id})",
        "latitude": round(store.latitude, 5),
        "longitude": round(store.longitude, 5),
        "radius": 75.0,
        "icon": "mdi:store",
        "passive": False,
    }


def is_owned_zone(item, spec):
    """Only update/delete a previously recorded, unmodified zone."""
    return item is not None and all(item.get(key) == value for key, value in spec.items())


def zones_enabled(options: Mapping, data: Mapping, *, key: str, default: bool) -> bool:
    """Resolve the opt-in flag: options win over the initial config entry data."""
    return bool(options.get(key, data.get(key, default)))
