"""Service registration for Action Discounter.

Three services are exposed:

* ``action_eu_discounter.receipt_search`` - search a logged-in customer's digital receipts
  by keyword / article code / EAN and return matching dates.
* ``action_eu_discounter.refresh_data`` - force an immediate refresh of all loaded entries.
* ``action_eu_discounter.notify_profile`` - dispatch a profile's current matches through
  the custom notification channel the user wired up for family / friends / etc. The
  profile's ``notify_data_template`` may reference the ``{{ title }}`` and
  ``{{ message }}`` variables filled in from the matches digest.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.template import Template
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.script import Script
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN

from .const import (
    ATTR_FORCE,
    ATTR_MAX_RECEIPTS,
    ATTR_PROFILE_ID,
    ATTR_QUERY,
    DOMAIN,
    SERVICE_NOTIFY_PROFILE,
    SERVICE_RECEIPT_SEARCH,
    SERVICE_REFRESH_DATA,
)
from .coordinator import ActionDataUpdateCoordinator
from .infrastructure.http_client import ActionHttpError
from .domain.models import MatchDigest, UserAlertProfile
from .domain.services import build_android_intent_url, render_match_digest

RECEIPT_SEARCH_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_QUERY): vol.All(str, vol.Length(min=1)),
        vol.Optional(ATTR_MAX_RECEIPTS, default=0): vol.All(
            vol.Coerce(int), vol.Range(min=0)
        ),
    }
)

NOTIFY_PROFILE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_PROFILE_ID): vol.All(str, vol.Length(min=1)),
        vol.Optional(ATTR_FORCE, default=False): bool,
    }
)


def async_register_services(hass: HomeAssistant) -> None:
    """Register the integration's domain services exactly once."""
    if hass.services.has_service(DOMAIN, SERVICE_RECEIPT_SEARCH):
        return

    hass.services.async_register(
        DOMAIN,
        SERVICE_RECEIPT_SEARCH,
        _build_receipt_search_handler(hass),
        schema=RECEIPT_SEARCH_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REFRESH_DATA,
        _build_refresh_handler(hass),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_NOTIFY_PROFILE,
        _build_notify_profile_handler(hass),
        schema=NOTIFY_PROFILE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )


def _first_coordinator(hass: HomeAssistant) -> ActionDataUpdateCoordinator:
    """Return the first loaded coordinator or raise a user-facing error."""
    entries = hass.config_entries.async_entries(DOMAIN)
    if not entries:
        raise HomeAssistantError("No Action Discounter config entry is loaded.")
    return entries[0].runtime_data


def _build_receipt_search_handler(hass: HomeAssistant):
    """Build the ``receipt_search`` service handler closed over hass."""

    async def handle(call: ServiceCall) -> dict[str, Any]:
        """Search digital receipts by keyword or article code and return receipt dates."""
        coordinator = _first_coordinator(hass)
        try:
            hits = await coordinator.async_search_receipts(
                query=call.data[ATTR_QUERY],
                max_receipts=call.data[ATTR_MAX_RECEIPTS],
            )
        except (PermissionError, ActionHttpError) as err:
            raise HomeAssistantError(str(err)) from err

        return {
            "query": call.data[ATTR_QUERY],
            "match_count": len(hits),
            "receipt_dates": [hit.purchase_date.isoformat() for hit in hits],
            "matches": [
                {
                    "receipt_id": hit.receipt_id,
                    "purchase_date": hit.purchase_date.isoformat(),
                    "weekday": hit.weekday_label,
                    "store_name": hit.store_name,
                    "total_amount": hit.total_amount,
                    "matched_items": [
                        {
                            "description": item.description,
                            "article_code": item.article_code,
                            "ean": item.ean,
                            "quantity": item.quantity,
                            "total_price": item.total_price,
                        }
                        for item in hit.matched_items
                    ],
                }
                for hit in hits
            ],
        }

    return handle


def _build_refresh_handler(hass: HomeAssistant):
    """Build the ``refresh_data`` handler closed over hass."""

    async def handle(call: ServiceCall) -> None:
        """Force an immediate refresh on all loaded coordinators."""
        for entry in hass.config_entries.async_entries(DOMAIN):
            coordinator: ActionDataUpdateCoordinator = entry.runtime_data
            await coordinator.async_request_refresh()

    return handle


def _build_notify_profile_handler(hass: HomeAssistant):
    """Build the ``notify_profile`` handler closed over hass."""

    async def handle(call: ServiceCall) -> dict[str, Any]:
        """Dispatch a profile's current matches through its notification channel."""
        coordinator = _first_coordinator(hass)
        profile_id = call.data.get(ATTR_PROFILE_ID)
        force: bool = call.data.get(ATTR_FORCE, False)

        if profile_id is None:
            profiles = coordinator.get_user_profiles()
            owned = [p for p in profiles if p.person_entity_id and call.context.user_id
                     and (state := hass.states.get(p.person_entity_id)) is not None
                     and state.attributes.get("user_id") == call.context.user_id]
            candidates = owned or profiles
            if len(candidates) != 1:
                raise HomeAssistantError("Select a product alert when no unique profile can be determined.")
            profile = candidates[0]
            profile_id = profile.profile_id
        else:
            profile = _find_profile(coordinator, profile_id)
        channel = profile.channel
        if channel is None and not profile.person_entity_id and not profile.notification_actions:
            raise HomeAssistantError(
                f"Profile {profile_id!r} has no notification channel configured."
            )

        matches = (
            coordinator.data.user_matches.get(profile.profile_id, []) if coordinator.data else []
        )
        if not matches and not force:
            # Silent skip so a routine automation call stays quiet when nothing matched.
            return {"dispatched": False, "match_count": 0, "service": channel.service if channel else "automatic"}

        locale_name = coordinator.locale.country_name
        digest = render_match_digest(profile, matches, locale_country_name=locale_name)
        if profile.notification_actions or (profile.person_entity_id and channel is None):
            await async_dispatch_product_alert(hass, profile, digest, context=call.context)
            return {"dispatched": True, "match_count": len(matches), "service": "product_alert",
                    "title": digest.title, "message": digest.message}
        payload = _render_channel_payload(hass, channel.data_template, digest)

        domain, _, service = channel.service.partition(".")
        if not domain or not service:
            raise HomeAssistantError(
                f"Profile {profile_id!r} has an invalid notify service: {channel.service!r}."
            )
        await hass.services.async_call(domain, service, payload, blocking=False)
        return {
            "dispatched": True,
            "match_count": len(matches),
            "service": channel.service,
            "title": digest.title,
            "message": digest.message,
        }

    return handle


def _find_profile(
    coordinator: ActionDataUpdateCoordinator, profile_id: str
) -> UserAlertProfile:
    """Return the profile matching ``profile_id`` or raise a user-facing error."""
    for profile in coordinator.get_user_profiles():
        if profile_id in (profile.profile_id, profile.nickname, profile.person_entity_id):
            return profile
    raise HomeAssistantError(f"Unknown Action profile: {profile_id!r}.")


def _render_channel_payload(
    hass: HomeAssistant,
    data_template: dict[str, str],
    digest: MatchDigest,
) -> dict[str, Any]:
    """Render the profile's data template with digest variables.

    Available template variables:

    * ``{{ title }}`` - the digest title (e.g. "Action alert for Partner · Germany")
    * ``{{ message }}`` - plain-text match list, one line per product with the URL
      appended; safe for every channel
    * ``{{ markdown }}`` - same list as Markdown ``[Title](url)`` links; use for
      Telegram / Discord / Matrix / Slack
    * ``{{ matches }}`` - structured list of dicts (``title``, ``url``, ``article_code``,
      ``kind``) for custom layouts
    * ``{{ match_count }}`` - integer count of all matches (not only the preview)

    If the template provides no explicit ``title`` or ``message`` key, the plain digest
    values are added so generic notify-style services still receive them.
    """
    enriched_matches = [
        {
            **match,
            "android_intent_url": (
                build_android_intent_url(match["url"]) if match.get("url") else None
            ),
        }
        for match in digest.matches
    ]
    variables: dict[str, Any] = {
        "title": digest.title,
        "message": digest.message,
        "markdown": digest.markdown,
        "matches": enriched_matches,
        "match_count": len(digest.matches),
    }
    rendered: dict[str, Any] = {}
    for key, raw_value in (data_template or {}).items():
        if isinstance(raw_value, str) and ("{{" in raw_value or "{%" in raw_value):
            rendered[key] = Template(raw_value, hass).async_render(variables=variables)
        else:
            rendered[key] = raw_value

    rendered.setdefault("title", digest.title)
    rendered.setdefault("message", digest.message)
    return rendered


async def async_dispatch_product_alert(hass, profile, digest, *, context=None):
    """Dispatch a configured action or route only to the person's own mobile devices."""
    if profile.notification_actions:
        script = Script(hass, list(profile.notification_actions), "Action product alert", DOMAIN)
        await script.async_run(run_variables={
            "title": digest.title, "message": digest.message,
            "markdown": digest.markdown, "matches": list(digest.matches),
        }, context=context)
        return
    person = hass.states.get(profile.person_entity_id) if profile.person_entity_id else None
    user_id = person.attributes.get("user_id") if person else None
    if not user_id:
        raise HomeAssistantError("The selected person has no associated Home Assistant user.")
    registry = er.async_get(hass)
    targets = []
    for entry in hass.config_entries.async_entries("mobile_app"):
        if entry.data.get("user_id") != user_id:
            continue
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
            if entity.domain != "notify" or entity.disabled_by is not None:
                continue
            state = hass.states.get(entity.entity_id)
            if state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                targets.append(entity.entity_id)
    if targets:
        await hass.services.async_call("notify", "send_message", {
            "entity_id": sorted(set(targets)), "title": digest.title, "message": digest.message,
        }, blocking=True, context=context)
        return
    # Legacy mobile_app installations expose individual services rather than notify entities.
    from homeassistant.components.mobile_app.util import get_notify_service
    services = set()
    for entry in hass.config_entries.async_entries("mobile_app"):
        if entry.data.get("user_id") != user_id or not entry.data.get("webhook_id"):
            continue
        try:
            service = get_notify_service(hass, entry.data["webhook_id"])
        except (KeyError, AttributeError):
            continue
        if service:
            name = service.removeprefix("notify.")
            if hass.services.has_service("notify", name):
                services.add(name)
    if not services:
        raise HomeAssistantError("No notification-enabled Companion App device belongs to this person.")
    for service in sorted(services):
        await hass.services.async_call("notify", service, {
            "title": digest.title, "message": digest.message,
        }, blocking=True, context=context)
