"""Resolve Companion App targets without ever guessing another user's device."""

from __future__ import annotations


def resolve_mobile_targets(entries, user_id, entities_for_entry, entity_ready,
                           supports_push, legacy_service, service_exists,
                           entity_service_available):
    """Select one notification route per enabled, owned registration."""
    targets, services = set(), set()
    if not user_id:
        return [], []
    for entry in entries:
        if entry.disabled_by is not None or entry.data.get("user_id") != user_id:
            continue
        webhook = entry.data.get("webhook_id")
        if not webhook:
            continue
        try:
            if not supports_push(webhook):
                continue
        except (KeyError, AttributeError):
            # The registration is not loaded yet.
            continue
        owned = {
            entity.entity_id for entity in entities_for_entry(entry)
            if entity.domain == "notify" and entity.disabled_by is None
            and entity_ready(entity.entity_id)
        } if entity_service_available else set()
        if owned:
            targets.update(owned)
            continue
        # Resolve the legacy service by webhook, never by a guessed device name.
        try:
            service = legacy_service(webhook)
        except (KeyError, AttributeError):
            continue
        if service and service_exists(name := service.removeprefix("notify.")):
            services.add(name)
    return sorted(targets), sorted(services)
