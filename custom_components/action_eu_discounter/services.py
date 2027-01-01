"""Service registration for Action.com Non-Food-Discounter.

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

import logging
from dataclasses import asdict
from typing import Any

import voluptuous as vol

# from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.script import Script
from homeassistant.helpers.template import Template

from .compat import get_coordinator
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
from .domain.models import MatchDigest, UserAlertProfile
from .domain.services import build_android_intent_url, render_match_digest
from .infrastructure.http_client import ActionHttpError
try:
    from .infrastructure.qr_code import svg_data_uri as receipt_qr_svg_data_uri
except ImportError:  # qrcode package not installed — receipt QR images are omitted
    def receipt_qr_svg_data_uri(_payload):  # type: ignore[misc]
        return None
from .infrastructure.receipt_urls import receipt_detail_url
from .notification_targets import resolve_mobile_targets

_LOGGER = logging.getLogger(__name__)

RECEIPT_SEARCH_SCHEMA = vol.Schema(
    {
        vol.Optional("entry_id"): str,
        # vol.Required(ATTR_QUERY): vol.All(str, vol.Length(min=1)),
        vol.Optional(ATTR_QUERY, default=""): str,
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

    for name in ("receipt_list", "receipt_detail", "receipt_original", "weekly_deals_list"):
        fields = {vol.Optional("entry_id"): str}
        if name in ("receipt_detail", "receipt_original"):
            fields[vol.Required("receipt_id")] = str
        if name == "receipt_detail":
            fields[vol.Optional("include_qr", default=True)] = bool
        schema = vol.Schema(fields)
        hass.services.async_register(DOMAIN, name, _build_data_handler(hass, name),
            schema=schema, supports_response=SupportsResponse.ONLY)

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
        schema=vol.Schema({
            vol.Optional("entry_id"): str,
            vol.Optional("refresh_images", default=False): bool,
        }),
        supports_response=SupportsResponse.OPTIONAL,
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
    entries = [entry for entry in hass.config_entries.async_entries(DOMAIN)
               if get_coordinator(hass, entry) is not None]
    if not entries:
        raise HomeAssistantError("No Action.com Non-Food-Discounter config entry is loaded.", translation_domain=DOMAIN, translation_key="no_entry")
    return get_coordinator(hass, entries[0])


def _build_receipt_search_handler(hass: HomeAssistant):
    """Build the ``receipt_search`` service handler closed over hass."""

    async def handle(call: ServiceCall) -> dict[str, Any]:
        """Search digital receipts by keyword or article code and return receipt dates."""
        await _require_account_access(hass, call)
        coordinator = _select_coordinator(hass, call.data.get("entry_id"))
        try:
            # hits = await coordinator.async_search_receipts(
            report = await coordinator.async_search_receipts_report(
                query=call.data[ATTR_QUERY],
                max_receipts=call.data[ATTR_MAX_RECEIPTS],
            )
        except PermissionError as err:
            raise HomeAssistantError(
                "Action.com account authentication is required.",
                translation_domain=DOMAIN, translation_key="receipt_auth_required",
            ) from err
        except ActionHttpError as err:
            raise HomeAssistantError(
                "Action.com receipt API request failed. Check the session and try again.",
                translation_domain=DOMAIN, translation_key="receipt_api_failed",
            ) from err

        hits = report.hits
        status = (
            "no_receipts_returned" if not report.scanned_receipts else
            "no_items_returned" if not report.scanned_items else
            "matches" if hits else "no_matches"
        )
        return {
            "query": call.data[ATTR_QUERY],
            "status": status,
            "scanned_receipts": report.scanned_receipts,
            "scanned_items": report.scanned_items,
            "match_count": len(hits),
            "receipt_dates": [hit.purchase_date.isoformat() for hit in hits],
            "matches": [
                {
                    "receipt_id": hit.receipt_id,
                    "purchase_date": hit.purchase_date.isoformat(),
                    "weekday": hit.weekday_label,
                    "store_name": hit.store_name,
                    "total_amount": hit.total_amount,
                    "currency": hit.currency or coordinator.locale.currency,
                    "store_id": hit.store_id,
                    "purchase_time": hit.purchase_time,
                    "store_street": hit.store_street,
                    "store_postal_code": hit.store_postal_code,
                    "store_city": hit.store_city,
                    "matched_items": [
                        {
                            "description": item.description,
                            "article_code": item.article_code,
                            "ean": item.ean,
                            "quantity": item.quantity,
                            "unit_price": item.unit_price,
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

    async def handle(call: ServiceCall) -> dict[str, int]:
        """Force an immediate refresh on all loaded coordinators."""
        refreshed_entries = 0
        refreshed_images = 0
        for entry in hass.config_entries.async_entries(DOMAIN):
            coordinator: ActionDataUpdateCoordinator = get_coordinator(hass, entry)
            if call.data.get("entry_id") and call.data["entry_id"] != entry.entry_id:
                continue
            await coordinator.async_request_refresh()
            refreshed_entries += 1
            if call.data.get("refresh_images"):
                refreshed = await coordinator.async_refetch_missing_images()
                refreshed_images += refreshed
                _LOGGER.debug(
                    "Refetched %d missing Action.com product images for %s",
                    refreshed,
                    entry.entry_id,
                )
        return {"refreshed_entries": refreshed_entries, "refreshed_images": refreshed_images}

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
                raise HomeAssistantError(
                    "Select a product alert when no unique profile can be determined.",
                    translation_domain=DOMAIN, translation_key="notify_profile_ambiguous",
                )
            profile = candidates[0]
            profile_id = profile.profile_id
        else:
            profile = _find_profile(coordinator, profile_id)
        channel = profile.channel
        if channel is None and not profile.person_entity_id and not profile.notification_actions:
            raise HomeAssistantError(
                f"Profile {profile_id!r} has no notification channel configured.",
                translation_domain=DOMAIN, translation_key="notify_channel_missing",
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
    raise HomeAssistantError(f"Unknown Action.com profile: {profile_id!r}.")


def _render_channel_payload(
    hass: HomeAssistant,
    data_template: dict[str, str],
    digest: MatchDigest,
) -> dict[str, Any]:
    """Render the profile's data template with digest variables.

    Available template variables:

    * ``{{ title }}`` - the digest title (e.g. "Action.com alert for Partner · Germany")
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


def _render_action_templates(hass, value, variables):
    """Render Jinja in nested custom action fields before the action is invoked.

    Some custom notify actions forward message fields without Home Assistant's usual
    script-template pass. Rendering the selected action data explicitly ensures that
    ``{{ title }}`` and ``{{ message }}`` arrive as values instead of literal text.
    """
    if isinstance(value, dict):
        return {
            key: _render_action_templates(hass, item, variables)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_render_action_templates(hass, item, variables) for item in value]
    if isinstance(value, tuple):
        return tuple(_render_action_templates(hass, item, variables) for item in value)
    if isinstance(value, str) and ("{{" in value or "{%" in value):
        return Template(value, hass).async_render(variables=variables)
    return value


async def async_dispatch_product_alert(hass, profile, digest, *, context=None):
    """Dispatch a configured action or route only to the person's own mobile devices."""
    if profile.notification_actions:
        variables = {
            "title": digest.title,
            "message": digest.message,
            "markdown": digest.markdown,
            "matches": list(digest.matches),
        }
        actions = _render_action_templates(hass, list(profile.notification_actions), variables)
        script = Script(hass, actions, "Action.com product alert", DOMAIN)
        await script.async_run(run_variables=variables, context=context)
        return
    if profile.channel is not None:
        # Older config-flow profiles store their custom service as a
        # NotificationChannel. Keep those profiles working after the newer
        # ActionSelector was introduced; otherwise they fall through to mobile
        # device discovery and fail even though a custom notify service exists.
        domain, separator, service = profile.channel.service.partition(".")
        if not separator or not domain or not service:
            raise HomeAssistantError(
                "The configured product-alert notification service is invalid.",
                translation_domain=DOMAIN,
                translation_key="notify_invalid_service",
            )
        _LOGGER.debug(
            "Dispatching Action.com product alert through configured service %s.%s",
            domain,
            service,
        )
        await hass.services.async_call(
            domain,
            service,
            _render_channel_payload(hass, profile.channel.data_template, digest),
            blocking=True,
            context=context,
        )
        return
    person = hass.states.get(profile.person_entity_id) if profile.person_entity_id else None
    user_id = person.attributes.get("user_id") if person else None
    if not user_id:
        raise HomeAssistantError(
            "The selected person has no associated Home Assistant user.",
            translation_domain=DOMAIN, translation_key="notify_person_without_user",
        )
    # Resolve each owned registration independently, supporting both modern and legacy HA.
    # An unknown notify state is normal before the first notification.
    from homeassistant.components.mobile_app.util import get_notify_service, supports_push

    registry = er.async_get(hass)
    targets, services = resolve_mobile_targets(
        hass.config_entries.async_entries("mobile_app"), user_id,
        lambda entry: er.async_entries_for_config_entry(registry, entry.entry_id),
        lambda entity_id: (
            (state := hass.states.get(entity_id)) is not None
            and state.state != STATE_UNAVAILABLE
        ),
        lambda webhook: supports_push(hass, webhook),
        lambda webhook: get_notify_service(hass, webhook),
        lambda name: hass.services.has_service("notify", name),
        hass.services.has_service("notify", "send_message"),
    )
    if not targets and not services:
        raise HomeAssistantError(
            "No notification-enabled Companion App device belongs to this person.",
            translation_domain=DOMAIN, translation_key="notify_no_companion_device",
        )
    if targets:
        await hass.services.async_call("notify", "send_message", {
            "entity_id": targets, "title": digest.title, "message": digest.message,
        }, blocking=True, context=context)
    for service in services:
        await hass.services.async_call("notify", service, {
            "title": digest.title, "message": digest.message,
        }, blocking=True, context=context)

    # Previous implementation (retained for reference):
    # registry = er.async_get(hass)
    # targets = []
    # for entry in hass.config_entries.async_entries("mobile_app"):
    #     if entry.data.get("user_id") != user_id:
    #         continue
    #     for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
    #         if entity.domain != "notify" or entity.disabled_by is not None:
    #             continue
    #         state = hass.states.get(entity.entity_id)
    #         if state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
    #             targets.append(entity.entity_id)
    # if targets:
    #     await hass.services.async_call("notify", "send_message", {
    #         "entity_id": sorted(set(targets)), "title": digest.title, "message": digest.message,
    #     }, blocking=True, context=context)
    #     return
    # # Legacy mobile_app installations expose individual services rather than notify entities.
    # from homeassistant.components.mobile_app.util import get_notify_service
    # services = set()
    # for entry in hass.config_entries.async_entries("mobile_app"):
    #     if entry.data.get("user_id") != user_id or not entry.data.get("webhook_id"):
    #         continue
    #     try:
    #         service = get_notify_service(hass, entry.data["webhook_id"])
    #     except (KeyError, AttributeError):
    #         continue
    #     if service:
    #         name = service.removeprefix("notify.")
    #         if hass.services.has_service("notify", name):
    #             services.add(name)
    # if not services:
    #     raise HomeAssistantError("No notification-enabled Companion App device belongs to this person.")
    # for service in sorted(services):
    #     await hass.services.async_call("notify", service, {
    #         "title": digest.title, "message": digest.message,
    #     }, blocking=True, context=context)


async def _require_account_access(hass, call):
    """Protect private purchase data from other household users."""
    if call.context.user_id is not None:
        user = await hass.auth.async_get_user(call.context.user_id)
        if user is None or not user.is_admin:
            raise HomeAssistantError("Only Home Assistant administrators can access Action.com receipts.", translation_domain=DOMAIN, translation_key="receipt_admin")


def _select_coordinator(hass, entry_id=None):
    entries = [entry for entry in hass.config_entries.async_entries(DOMAIN)
               if get_coordinator(hass, entry) is not None]
    if entry_id:
        entries = [entry for entry in entries if entry.entry_id == entry_id]
    if len(entries) != 1:
        raise HomeAssistantError("Select a unique loaded Action.com integration entry.", translation_domain=DOMAIN, translation_key="select_entry")
    return get_coordinator(hass, entries[0])


def _serialize_product(item):
    return {
        "title": item.title, "article_code": item.article_code, "ean": item.ean,
        "url": item.url, "price": item.price, "regular_price": item.regular_price,
        "unit_price": item.unit_price, "currency": item.currency,
        "description": item.description, "brand": item.brand,
        "category_slug": item.category_slug,
        "category_slugs": list(item.category_slugs),
        "image_url": item.image_url, "scope": item.deal_week_scope,
        "valid_from": item.valid_from.isoformat() if item.valid_from else None,
        "valid_to": item.valid_to.isoformat() if item.valid_to else None,
    }


def _serialize_receipt(coordinator, detail):
    """Return only one Action.com receipt object for the HA card/viewer."""
    receipt_summary = detail.summary
    barcode_value = detail.qr_code or detail.barcode
    barcode_image = (
        receipt_qr_svg_data_uri(detail.qr_code)
        if detail.qr_code
        else detail.barcode_svg or receipt_qr_svg_data_uri(detail.barcode)
    )
    member_id = str(detail.membership_id or "").strip()
    compact_member_id = "".join(member_id.split())
    member_card = None
    if compact_member_id:
        member_card = compact_member_id if "*" in compact_member_id else (
            "*" * max(0, len(compact_member_id) - 4) + compact_member_id[-4:]
        )
    return {
        "receipt_id": receipt_summary.receipt_id,
        "detail_url": receipt_detail_url(coordinator.locale, receipt_summary.receipt_id),
        "items": [asdict(item) for item in detail.line_items],
        "barcode": barcode_value,
        "barcode_svg": barcode_image,
        "receipt_number": detail.receipt_number,
        "membership_card_masked": member_card,
        "total_quantity": detail.total_quantity,
        "subtotal_amount": detail.subtotal_amount,
        "employee_discount_amount": detail.employee_discount_amount,
        "other_discount_amount": detail.other_discount_amount,
        "vat_breakdown": [asdict(row) for row in detail.vat_breakdown],
        "payment_methods": list(detail.payment_methods),
        "warranty_years": detail.warranty_years,
        "returnable": detail.returnable,
        "return_days": detail.return_days,
        "return_days_left": detail.return_days_left,
        "last_return_date": detail.last_return_date,
        "purchase_date": receipt_summary.purchase_date.isoformat(),
        "purchase_time": receipt_summary.purchase_time,
        "store_name": receipt_summary.store_name,
        "store_id": receipt_summary.store_id,
        "store_street": receipt_summary.store_street,
        "store_postal_code": receipt_summary.store_postal_code,
        "store_city": receipt_summary.store_city,
        "store_address": receipt_summary.store_address,
        "date_time_format": receipt_summary.date_time_format,
        "formatted_total_amount": receipt_summary.formatted_total_amount,
        "total_amount": receipt_summary.total_amount,
        "currency": receipt_summary.currency or coordinator.locale.currency,
        "archived": True,
        "source": "Action.com",
    }


def _build_data_handler(hass, name):
    async def handle(call):
        try:
            coordinator = _select_coordinator(hass, call.data.get("entry_id"))
        except Exception:
            if name == "weekly_deals_list":
                _LOGGER.exception(
                    "Weekly offers request could not select a loaded Action.com entry"
                )
            raise
        if name == "weekly_deals_list":
            try:
                if not coordinator.data:
                    raise HomeAssistantError("Action.com catalog has not loaded yet.", translation_domain=DOMAIN, translation_key="catalog_unavailable")
                # Surface the account sign-in flag so the Lovelace card can gate the
                # ``upcoming`` filter for users without a verified Action.com session.
                return {"items": [_serialize_product(i) for i in coordinator.data.weekly_deals],
                        "periods": coordinator.offer_periods, "sources": coordinator.offer_sources,
                        "is_authenticated": coordinator.is_authenticated,
                        "offer_counts_by_week": {
                            scope: sum(i.deal_week_scope == scope for i in coordinator.data.weekly_deals)
                            for scope in ("current_week", "next_week", "week_3", "week_4")
                        }}
            except Exception:
                _LOGGER.exception(
                    "Weekly offers request failed for Action.com entry %s",
                    getattr(getattr(coordinator, "config_entry", None), "entry_id", "unknown"),
                )
                raise
        await _require_account_access(hass, call)
        try:
            summaries = await coordinator.async_list_receipts()
            if name == "receipt_list":
                return {"receipts": [{**asdict(item),
                    "purchase_date": item.purchase_date.isoformat(),
                    "detail_url": receipt_detail_url(coordinator.locale, item.receipt_id)}
                    for item in summaries]}
            summary = next((i for i in summaries if i.receipt_id == call.data["receipt_id"]), None)
            if summary is None:
                raise HomeAssistantError("Receipt not found in this account.", translation_domain=DOMAIN, translation_key="receipt_not_found")
            if name == "receipt_original":
                detail = await coordinator.async_get_receipt(summary, include_qr=True)
                return _serialize_receipt(coordinator, detail)
            detail = await coordinator.async_get_receipt(
                summary, include_qr=call.data.get("include_qr", True)
            )
            return _serialize_receipt(coordinator, detail)
        except PermissionError as err:
            raise HomeAssistantError(
                "Action.com account authentication is required.",
                translation_domain=DOMAIN, translation_key="receipt_auth_required",
            ) from err
        except ActionHttpError as err:
            raise HomeAssistantError(
                "Action.com receipt API request failed. Check the session and try again.",
                translation_domain=DOMAIN, translation_key="receipt_api_failed",
            ) from err
    return handle
