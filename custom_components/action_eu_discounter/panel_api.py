"""Authenticated data API for the Action.com sidebar panel."""

from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import asdict
from time import time
from typing import Any

from aiohttp import web

try:
    from homeassistant.helpers.http import HomeAssistantView
except ImportError:  # Home Assistant 2023.12 and older
    from homeassistant.components.http import HomeAssistantView

from .compat import get_coordinator
from .config_flow import _commit_profile, _normalize_profile_values
from .const import (
    CONF_HREFLANG,
    CONF_PROFILE_CATEGORIES,
    CONF_PROFILE_DEAL_SCOPE,
    CONF_PROFILE_ENABLED,
    CONF_PROFILE_SHOW_IN_PANEL,
    CONF_PROFILE_ID,
    CONF_PROFILE_INCLUDE_DEALS,
    CONF_PROFILE_INCLUDE_NEW,
    CONF_PROFILE_KEYWORDS,
    CONF_PROFILE_NICKNAME,
    CONF_PROFILE_PERSON,
    CONF_USER_PROFILES,
    DOMAIN,
)
from .domain.models import ProductItem, ReceiptSearchHit
from .infrastructure.http_client import ActionHttpError
from .infrastructure.receipt_archive import ReceiptArchive
from .infrastructure.receipt_urls import receipt_detail_url
from .services import _serialize_receipt
from .sidebar_panel import _is_panel_enabled

_LOGGER = logging.getLogger(__name__)
_PANEL_JOBS = "panel_search_jobs"
_JOB_TTL_SECONDS = 900
_MAX_PANEL_JOBS = 8


def _loaded_entries(hass):
    entries = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        enabled = _is_panel_enabled(entry)
        coordinator = get_coordinator(hass, entry) if enabled else None
        if enabled and coordinator is not None:
            entries.append(entry)
    return entries


def _serialize_product(item: ProductItem, entry_id: str) -> dict[str, Any]:
    return {
        "entry_id": entry_id,
        "title": item.title,
        "article_code": item.article_code,
        "ean": item.ean,
        "url": item.url,
        "price": item.price,
        "regular_price": item.regular_price,
        "unit_price": item.unit_price,
        "currency": item.currency,
        "description": item.description,
        "brand": item.brand,
        "category_slug": item.category_slug,
        "category_slugs": list(item.category_slugs),
        "image_url": item.image_url,
        "is_new": bool(item.is_new),
        "is_weekly_deal": bool(item.is_weekly_deal),
        "scope": item.deal_week_scope,
        "valid_from": item.valid_from.isoformat() if item.valid_from else None,
        "valid_to": item.valid_to.isoformat() if item.valid_to else None,
    }


def _person_label(hass, person_id: str | None) -> str:
    if not person_id:
        return ""
    state = hass.states.get(person_id)
    if state is None:
        return person_id
    return str(state.attributes.get("friendly_name") or state.name or person_id)


def _serialize_profile(hass, raw: dict[str, Any], entry_id: str) -> dict[str, Any]:
    person = raw.get(CONF_PROFILE_PERSON)
    return {
        "entry_id": entry_id,
        "profile_id": str(raw.get(CONF_PROFILE_ID) or ""),
        "nickname": str(raw.get(CONF_PROFILE_NICKNAME) or ""),
        "person_entity_id": person,
        "person_name": _person_label(hass, person),
        "display_name": str(raw.get(CONF_PROFILE_NICKNAME) or "").strip()
        or _person_label(hass, person)
        or str(raw.get(CONF_PROFILE_ID) or "Produktalarm"),
        "keywords": _normalize_profile_values(raw.get(CONF_PROFILE_KEYWORDS)),
        "categories": _normalize_profile_values(raw.get(CONF_PROFILE_CATEGORIES)),
        "include_new_arrivals": bool(raw.get(CONF_PROFILE_INCLUDE_NEW, True)),
        "include_weekly_deals": bool(raw.get(CONF_PROFILE_INCLUDE_DEALS, True)),
        "deal_scope": raw.get(CONF_PROFILE_DEAL_SCOPE, "current_week"),
        "enabled": bool(raw.get(CONF_PROFILE_ENABLED, True)),
        "show_in_panel": bool(raw.get(CONF_PROFILE_SHOW_IN_PANEL, False)),
        "auto_notify": bool(raw.get("auto_notify", False)),
    }


def _serialize_summary(coordinator, summary, entry_id, archived_ids):
    return {
        **asdict(summary),
        "entry_id": entry_id,
        "purchase_date": summary.purchase_date.isoformat(),
        "detail_url": receipt_detail_url(coordinator.locale, summary.receipt_id),
        "currency": summary.currency or coordinator.locale.currency,
        "archived": summary.receipt_id in archived_ids,
    }


def _serialize_search_hit(coordinator, hit: ReceiptSearchHit, entry_id: str) -> dict:
    return {
        "entry_id": entry_id,
        "receipt_id": hit.receipt_id,
        "purchase_date": hit.purchase_date.isoformat(),
        "weekday": hit.weekday_label,
        "store_name": hit.store_name,
        "store_id": hit.store_id,
        "purchase_time": hit.purchase_time,
        "store_street": hit.store_street,
        "store_postal_code": hit.store_postal_code,
        "store_city": hit.store_city,
        "store_address": hit.store_address,
        "total_amount": hit.total_amount,
        "currency": hit.currency or coordinator.locale.currency,
        "detail_url": receipt_detail_url(coordinator.locale, hit.receipt_id),
        "matched_items": [asdict(item) for item in hit.matched_items],
    }


async def async_panel_data(hass) -> dict[str, Any]:
    """Aggregate catalog data and local receipt summaries for enabled entries."""
    entries = []
    receipts = []
    receipt_tab_available = False
    configured_entries = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if _is_panel_enabled(entry)
    ]
    loaded_entries = _loaded_entries(hass)
    loaded_ids = {entry.entry_id for entry in loaded_entries}
    _LOGGER.debug(
        "Action.com panel bootstrap started: configured=%d loaded=%d entry_ids=%s",
        len(configured_entries),
        len(loaded_entries),
        [entry.entry_id for entry in configured_entries],
    )
    for entry in configured_entries:
        if entry.entry_id not in loaded_ids:
            _LOGGER.warning(
                "Action.com panel entry %s is enabled but has no coordinator; "
                "panel data cannot be loaded until the config entry setup completes",
                entry.entry_id,
            )
    for entry in loaded_entries:
        coordinator = get_coordinator(hass, entry)
        snapshot = coordinator.data
        raw_profiles = (
            entry.options.get(CONF_USER_PROFILES, entry.data.get(CONF_USER_PROFILES, [])) or []
        )
        profiles = [_serialize_profile(hass, p, entry.entry_id) for p in raw_profiles]
        match_keys: dict[str, list[str]] = {}
        if snapshot:
            for profile_id, matches in snapshot.user_matches.items():
                match_keys[f"{entry.entry_id}:{profile_id}"] = [
                    _product_key(match.product) for match in matches
                ]
        # Fetching the account's full history belongs to the Receipts tab, so
        # opening the panel only reads local receipt data and stays responsive.
        try:
            summaries = await coordinator.async_list_archived_receipts(ensure_auth=False)
            archived_ids = await coordinator.async_archived_receipt_ids()
        except Exception as err:
            # A damaged or temporarily inaccessible local SQLite archive must
            # not hide public catalog data or make the whole panel fail to load.
            _LOGGER.warning(
                "Local receipt archive unavailable for panel entry %s: %s",
                entry.entry_id,
                err,
            )
            summaries = []
            archived_ids = set()
        authenticated = bool(coordinator.is_authenticated)
        entry_receipts = [
            _serialize_summary(coordinator, item, entry.entry_id, archived_ids)
            for item in summaries
        ]
        receipts.extend(entry_receipts)
        # Keep the archive controls reachable for logged-out users and empty
        # databases as well. This also makes the local-only delete operation
        # discoverable before the first receipt has been archived.
        receipt_tab_available = True

        _LOGGER.debug(
            "Action.com panel entry %s snapshot: catalog_ready=%s authenticated=%s "
            "new=%d deals=%d categories=%d profiles=%d archived_receipts=%d",
            entry.entry_id,
            snapshot is not None,
            authenticated,
            len(snapshot.new_arrivals) if snapshot else 0,
            len(snapshot.weekly_deals) if snapshot else 0,
            len(snapshot.categories) if snapshot else 0,
            len(profiles),
            len(entry_receipts),
        )

        entries.append(
            {
                "entry_id": entry.entry_id,
                "title": entry.title,
                "hreflang": entry.data.get(CONF_HREFLANG, "de-de"),
                "currency": coordinator.locale.currency or "EUR",
                "is_authenticated": authenticated,
                "catalog_ready": snapshot is not None,
                "updated_at": coordinator.last_successful_fetch.isoformat()
                if coordinator.last_successful_fetch
                else None,
                "new_arrivals": [
                    _serialize_product(item, entry.entry_id) for item in snapshot.new_arrivals
                ]
                if snapshot
                else [],
                "weekly_deals": [
                    _serialize_product(item, entry.entry_id) for item in snapshot.weekly_deals
                ]
                if snapshot
                else [],
                "categories": [asdict(item) for item in snapshot.categories] if snapshot else [],
                "profiles": profiles,
                "match_keys": match_keys,
                "deal_periods": coordinator.offer_periods,
            }
        )
    receipts.sort(
        key=lambda item: (
            item.get("purchase_date") or "",
            item.get("purchase_time") or "",
            item.get("receipt_id") or "",
        ),
        reverse=True,
    )
    payload = {
        "entries": entries,
        "configured_entry_count": len(configured_entries),
        "pending_entry_count": len(configured_entries) - len(loaded_ids),
        "receipts": receipts,
        "receipts_available": receipt_tab_available,
        "people": [
            {
                "entity_id": state.entity_id,
                "name": (state.attributes.get("friendly_name") or state.name),
            }
            for state in hass.states.async_all("person")
        ],
        "generated_at": time(),
    }
    payload["diagnostics"] = {
        "configured_entry_count": len(configured_entries),
        "loaded_entry_count": len(loaded_entries),
        "pending_entry_count": len(configured_entries) - len(loaded_ids),
        "entry_ids": [entry.entry_id for entry in configured_entries],
        "catalog_ready_entries": [
            entry["entry_id"] for entry in entries if entry["catalog_ready"]
        ],
        "authenticated_entries": [
            entry["entry_id"] for entry in entries if entry["is_authenticated"]
        ],
        "new_arrival_count": sum(len(entry["new_arrivals"]) for entry in entries),
        "weekly_deal_count": sum(len(entry["weekly_deals"]) for entry in entries),
        "category_count": sum(len(entry["categories"]) for entry in entries),
        "receipt_count": len(receipts),
    }
    _LOGGER.debug(
        "Action.com panel bootstrap completed: entries=%d pending=%d "
        "new=%d deals=%d categories=%d receipts=%d authenticated=%s",
        len(entries),
        payload["pending_entry_count"],
        payload["diagnostics"]["new_arrival_count"],
        payload["diagnostics"]["weekly_deal_count"],
        payload["diagnostics"]["category_count"],
        len(receipts),
        payload["diagnostics"]["authenticated_entries"],
    )
    return payload


async def async_panel_receipts(hass) -> list[dict[str, Any]]:
    """Fetch receipt summaries on demand when the user opens the receipts tab."""
    receipts = []
    for entry in _loaded_entries(hass):
        coordinator = get_coordinator(hass, entry)
        try:
            summaries = await coordinator.async_list_receipts()
        except PermissionError:
            summaries = await coordinator.async_list_archived_receipts(ensure_auth=False)
        except ActionHttpError as err:
            _LOGGER.debug(
                "Receipt summaries unavailable for panel entry %s: %s",
                entry.entry_id,
                err,
            )
            summaries = await coordinator.async_list_archived_receipts(ensure_auth=False)
        archived_ids = await coordinator.async_archived_receipt_ids()
        receipts.extend(
            _serialize_summary(coordinator, item, entry.entry_id, archived_ids)
            for item in summaries
        )
    receipts.sort(
        key=lambda item: (
            item.get("purchase_date") or "",
            item.get("purchase_time") or "",
            item.get("receipt_id") or "",
        ),
        reverse=True,
    )
    return receipts


def _product_key(item: ProductItem) -> str:
    return str(item.article_code or item.ean or item.url or item.title)


def _find_loaded_entry(hass, entry_id: str):
    for entry in _loaded_entries(hass):
        if entry.entry_id == entry_id:
            return entry, get_coordinator(hass, entry)
    return None, None


class ActionPanelView(HomeAssistantView):
    """Serve panel data and admin-only mutations through HA's authenticated HTTP API."""

    url = "/api/action_eu_discounter/panel"
    name = "api:action_eu_discounter:panel"
    requires_auth = True

    def __init__(self, hass):
        self.hass = hass

    def _require_admin(self, request):
        user = request.get("hass_user")
        if user is None or not user.is_admin:
            _LOGGER.warning(
                "Rejected Action.com panel %s request because administrator access is required",
                getattr(request, "method", "unknown"),
            )
            raise web.HTTPForbidden(
                text=("Only Home Assistant administrators can use this panel API.")
            )

    async def get(self, request):
        self._require_admin(request)
        action = request.query.get("action", "bootstrap")
        _LOGGER.debug("Action.com panel API request: method=GET action=%s", action)
        if action == "bootstrap":
            started = time()
            try:
                payload = await async_panel_data(self.hass)
            except asyncio.CancelledError:
                raise
            except Exception:
                _LOGGER.exception("Action.com panel bootstrap failed")
                raise
            _LOGGER.debug(
                "Action.com panel bootstrap completed in %.3fs: configured=%d loaded=%d pending=%d receipts=%d",
                time() - started,
                payload.get("configured_entry_count", 0),
                len(payload.get("entries", [])),
                payload.get("pending_entry_count", 0),
                len(payload.get("receipts", [])),
            )
            return self.json(payload)
        if action == "receipts":
            return self.json({"receipts": await async_panel_receipts(self.hass)})
        if action == "receipt":
            entry, coordinator = _find_loaded_entry(self.hass, request.query.get("entry_id", ""))
            if entry is None:
                raise web.HTTPNotFound(text="Action.com entry is unavailable.")
            receipt_id = request.query.get("receipt_id", "")
            summaries = await coordinator.async_list_receipts()
            summary = next((item for item in summaries if item.receipt_id == receipt_id), None)
            if summary is None:
                raise web.HTTPNotFound(text="Receipt is not available in this archive.")
            detail = await coordinator.async_get_receipt(
                summary, include_qr=request.query.get("include_qr", "true") == "true"
            )
            return self.json(_serialize_receipt(coordinator, detail))
        if action == "search_status":
            jobs = self.hass.data.get(DOMAIN, {}).get(_PANEL_JOBS, {})
            job = jobs.get(request.query.get("job_id", ""))
            if job is None or time() - job["created_at"] > _JOB_TTL_SECONDS:
                raise web.HTTPNotFound(text="Receipt search has expired.")
            return self.json(
                {
                    key: value
                    for key, value in job.items()
                    if key != "task" and not key.startswith("items:")
                }
            )
        raise web.HTTPBadRequest(text="Unknown panel request.")

    async def post(self, request):
        self._require_admin(request)
        try:
            body = await request.json()
        except (ValueError, TypeError):
            raise web.HTTPBadRequest(text="Invalid JSON body.") from None
        if not isinstance(body, dict):
            raise web.HTTPBadRequest(text="The request body must be an object.")
        action = body.get("action")
        _LOGGER.debug("Action.com panel API request: method=POST action=%s", action)
        if action == "panel_ready":
            element = str(body.get("element") or "")[:120]
            _LOGGER.info(
                "Action.com sidebar panel client connected: element=%s",
                element or "unknown",
            )
            return self.json({"ok": True})
        if action == "refresh":
            return await self._refresh(body)
        if action == "search":
            return await self._start_search(body)
        if action == "cancel_search":
            return await self._cancel_search(body)
        if action == "receipt_delete_all":
            return await self._delete_receipt_archives()
        if action == "profile_save":
            return await self._save_profile(body)
        if action == "profile_remove":
            return await self._remove_profile(body)
        raise web.HTTPBadRequest(text="Unknown panel action.")

    async def _refresh(self, body):
        entry_id = body.get("entry_id")
        entries = _loaded_entries(self.hass)
        if entry_id:
            entries = [entry for entry in entries if entry.entry_id == entry_id]
        if not entries:
            configured = [
                entry
                for entry in self.hass.config_entries.async_entries(DOMAIN)
                if _is_panel_enabled(entry)
            ]
            _LOGGER.warning(
                "Action.com panel refresh skipped: configured=%d loaded=0",
                len(configured),
            )
            return self.json({
                "ok": False,
                "pending_entries": len(configured),
                "message": "No enabled Action.com config entry is currently loaded.",
            })
        for entry in entries:
            coordinator = get_coordinator(self.hass, entry)
            await coordinator.async_request_refresh()
            if body.get("refresh_images", False):
                refreshed = await coordinator.async_refetch_missing_images()
                _LOGGER.debug(
                    "Action.com panel refreshed %d missing product images for %s",
                    refreshed,
                    entry.entry_id,
                )
            if body.get("receipts", False):
                try:
                    await coordinator.async_list_receipts(force_refresh=True)
                except PermissionError:
                    await coordinator.async_list_archived_receipts(ensure_auth=False)
        return self.json({"ok": True})

    async def _start_search(self, body):
        query = str(body.get("query") or "").strip()
        if len(query) < 1:
            raise web.HTTPBadRequest(text="Enter a receipt search term.")
        jobs = self.hass.data.setdefault(DOMAIN, {}).setdefault(_PANEL_JOBS, {})
        now = time()
        for job_id in [
            key for key, job in jobs.items() if now - job["created_at"] > _JOB_TTL_SECONDS
        ]:
            old = jobs.pop(job_id)
            task = old.get("task")
            if task is not None and not task.done():
                task.cancel()
        active = [job for job in jobs.values() if not job.get("done")]
        if len(active) >= _MAX_PANEL_JOBS:
            raise web.HTTPTooManyRequests(text="Too many receipt searches are running.")
        job_id = uuid.uuid4().hex
        job = {
            "job_id": job_id,
            "created_at": now,
            "query": query,
            "done": False,
            "searching": True,
            "processed_receipts": 0,
            "total_receipts": 0,
            "scanned_items": 0,
            "match_count": 0,
            "failed_entries": [],
            "matches": [],
        }
        jobs[job_id] = job
        job["task"] = self.hass.async_create_task(self._run_search(job))
        return self.json({"job_id": job_id, "query": query})

    async def _cancel_search(self, body):
        """Stop a superseded receipt scan so rapid edits do not stack work."""
        job_id = str(body.get("job_id") or "")
        jobs = self.hass.data.get(DOMAIN, {}).get(_PANEL_JOBS, {})
        job = jobs.get(job_id)
        if job is None:
            return self.json({"ok": True})
        task = job.get("task")
        if task is not None and not task.done():
            task.cancel()
        job["done"] = True
        job["searching"] = False
        return self.json({"ok": True})

    async def _delete_receipt_archives(self):
        """Delete receipt-only SQLite archives for every configured storefront."""
        jobs = self.hass.data.get(DOMAIN, {}).get(_PANEL_JOBS, {})
        active_tasks = []
        for job in jobs.values():
            task = job.get("task")
            if task is not None and not task.done():
                task.cancel()
                active_tasks.append(task)
            job["done"] = True
            job["searching"] = False
        if active_tasks:
            await asyncio.gather(*active_tasks, return_exceptions=True)

        entries = self.hass.config_entries.async_entries(DOMAIN)
        failures = []
        for entry in entries:
            try:
                coordinator = get_coordinator(self.hass, entry)
                if coordinator is not None:
                    await coordinator.async_delete_receipt_archive()
                else:
                    await ReceiptArchive(self.hass, entry.entry_id).async_delete()
            except Exception:
                _LOGGER.exception(
                    "Failed to delete Action.com receipt archive for entry %s",
                    entry.entry_id,
                )
                failures.append(entry.entry_id)
        if failures:
            _LOGGER.error(
                "Action.com receipt archive clear incomplete: failed=%d configured=%d",
                len(failures),
                len(entries),
            )
            raise web.HTTPInternalServerError(
                text=f"Could not clear {len(failures)} of {len(entries)} receipt archives."
            )
        _LOGGER.info(
            "Cleared local Action.com receipt archives for %d config entries",
            len(entries),
        )
        return self.json({"ok": True, "deleted_archives": len(entries)})

    async def _run_search(self, job):
        def append_matches(entry_id, coordinator, hits):
            existing = {(hit["entry_id"], hit["receipt_id"]) for hit in job["matches"]}
            for hit in hits:
                result = _serialize_search_hit(coordinator, hit, entry_id)
                key = (entry_id, result["receipt_id"])
                if key not in existing:
                    job["matches"].append(result)
                    existing.add(key)
            job["matches"].sort(
                key=lambda item: (item.get("purchase_date") or "", item.get("purchase_time") or ""),
                reverse=True,
            )
            job["match_count"] = len(job["matches"])

        async def run_entry(entry):
            coordinator = get_coordinator(self.hass, entry)
            try:
                if coordinator.is_authenticated:

                    async def on_summaries(total):
                        job["total_receipts"] += total

                    async def on_progress(processed, scanned_items, hits):
                        job["processed_receipts"] += 1
                        job["scanned_items"] += max(
                            0,
                            scanned_items - job.get(f"items:{entry.entry_id}", 0),
                        )
                        job[f"items:{entry.entry_id}"] = scanned_items
                        append_matches(entry.entry_id, coordinator, hits)

                    await coordinator.async_search_receipts_report(
                        job["query"], 0, on_summaries=on_summaries, on_progress=on_progress
                    )
                else:
                    summaries = await coordinator.async_list_archived_receipts(ensure_auth=False)
                    job["total_receipts"] += len(summaries)
                    for summary in summaries:
                        try:
                            detail = await coordinator.async_get_receipt(summary, include_qr=False)
                            from .domain.services import filter_receipts_by_query

                            hits = filter_receipts_by_query([detail], job["query"])
                            append_matches(entry.entry_id, coordinator, hits)
                            job["processed_receipts"] += 1
                            job["scanned_items"] += len(detail.line_items)
                        except Exception as err:
                            _LOGGER.debug(
                                "Could not search archived receipt %s: %s",
                                summary.receipt_id,
                                err,
                            )
                            job["processed_receipts"] += 1
            except asyncio.CancelledError:
                raise
            except (PermissionError, ActionHttpError) as err:
                _LOGGER.debug("Panel receipt search failed for %s: %s", entry.entry_id, err)
                job["failed_entries"].append(entry.title)
            except Exception:
                _LOGGER.exception(
                    "Panel receipt search failed for Action.com entry %s",
                    entry.entry_id,
                )
                job["failed_entries"].append(entry.title)

        try:
            await asyncio.gather(*(run_entry(entry) for entry in _loaded_entries(self.hass)))
        finally:
            job["done"] = True
            job["searching"] = False
            job["matches"].sort(
                key=lambda item: (item.get("purchase_date") or "", item.get("purchase_time") or ""),
                reverse=True,
            )

    async def _save_profile(self, body):
        entry_id = str(body.get("entry_id") or "")
        entry, _coordinator = _find_loaded_entry(self.hass, entry_id)
        if entry is None:
            raise web.HTTPNotFound(text="Enabled Action.com entry is unavailable.")
        submitted = body.get("profile")
        if not isinstance(submitted, dict):
            raise web.HTTPBadRequest(text="Profile data must be an object.")
        profiles = list(
            entry.options.get(CONF_USER_PROFILES, entry.data.get(CONF_USER_PROFILES, []))
        )
        profile_id = str(submitted.get(CONF_PROFILE_ID) or "").strip()
        previous = next((p for p in profiles if p.get(CONF_PROFILE_ID) == profile_id), {})
        draft = dict(previous)
        for key in (
            CONF_PROFILE_ID,
            CONF_PROFILE_NICKNAME,
            CONF_PROFILE_PERSON,
            CONF_PROFILE_KEYWORDS,
            CONF_PROFILE_CATEGORIES,
            CONF_PROFILE_INCLUDE_NEW,
            CONF_PROFILE_INCLUDE_DEALS,
            CONF_PROFILE_DEAL_SCOPE,
            CONF_PROFILE_ENABLED,
            CONF_PROFILE_SHOW_IN_PANEL,
            "auto_notify",
        ):
            if key in submitted:
                draft[key] = submitted[key]
        draft[CONF_PROFILE_KEYWORDS] = _normalize_profile_values(draft.get(CONF_PROFILE_KEYWORDS))
        draft[CONF_PROFILE_CATEGORIES] = _normalize_profile_values(
            draft.get(CONF_PROFILE_CATEGORIES)
        )
        if not profile_id:
            draft[CONF_PROFILE_ID] = uuid.uuid4().hex[:12]
        updated, errors = _commit_profile(draft, profiles)
        if errors:
            raise web.HTTPBadRequest(text="A profile needs a nickname or Home Assistant person.")
        merged = dict(entry.options)
        merged[CONF_USER_PROFILES] = updated
        self.hass.config_entries.async_update_entry(entry, options=merged)
        return self.json({"ok": True, "profile_id": draft[CONF_PROFILE_ID]})

    async def _remove_profile(self, body):
        entry_id = str(body.get("entry_id") or "")
        entry, _coordinator = _find_loaded_entry(self.hass, entry_id)
        if entry is None:
            raise web.HTTPNotFound(text="Enabled Action.com entry is unavailable.")
        profile_id = str(body.get(CONF_PROFILE_ID) or "")
        profiles = list(
            entry.options.get(CONF_USER_PROFILES, entry.data.get(CONF_USER_PROFILES, []))
        )
        updated = [p for p in profiles if p.get(CONF_PROFILE_ID) != profile_id]
        if len(updated) == len(profiles):
            raise web.HTTPNotFound(text="Product alert was not found.")
        merged = dict(entry.options)
        merged[CONF_USER_PROFILES] = updated
        self.hass.config_entries.async_update_entry(entry, options=merged)
        return self.json({"ok": True})


def async_register_panel_api(hass) -> None:
    """Register the single authenticated API view once per Home Assistant instance."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("panel_api_registered"):
        return
    hass.http.register_view(ActionPanelView(hass))
    domain_data["panel_api_registered"] = True
