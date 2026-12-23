"""Regression tests for the aggregated Action.com sidebar panel."""

from __future__ import annotations

import pytest

pytest.importorskip("homeassistant")

import asyncio
from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from custom_components.action_eu_discounter import panel_api, sidebar_panel
from custom_components.action_eu_discounter.application.use_cases import CatalogSnapshot
from custom_components.action_eu_discounter.const import (
    CONF_ENABLE_SIDEBAR_PANEL,
    CONF_PROFILE_CATEGORIES,
    CONF_PROFILE_ENABLED,
    CONF_PROFILE_ID,
    CONF_PROFILE_NICKNAME,
    CONF_PROFILE_PERSON,
    CONF_USER_PROFILES,
    DOMAIN,
)
from custom_components.action_eu_discounter.domain.models import (
    AlertMatch,
    CategoryNode,
    DigitalReceiptSummary,
    ProductItem,
)
from custom_components.action_eu_discounter.domain.services import compute_weekly_deal_window
from custom_components.action_eu_discounter.infrastructure.locale_registry import get_locale
from custom_components.action_eu_discounter.panel_api import (
    async_panel_data,
    async_panel_receipts,
)


class FakeStates:
    def __init__(self, states=()):
        self._states = {state.entity_id: state for state in states}

    def get(self, entity_id):
        return self._states.get(entity_id)

    def async_all(self, domain=None):
        return [
            state for state in self._states.values() if state.entity_id.startswith(f"{domain}.")
        ]


class FakeConfigEntries:
    def __init__(self, entries):
        self._entries = entries

    def async_entries(self, domain):
        assert domain == DOMAIN
        return self._entries


class FakeHass:
    def __init__(self, entries, states=()):
        self.data = {}
        self.config_entries = FakeConfigEntries(entries)
        self.states = FakeStates(states)


class FakeCoordinator:
    def __init__(self, *, authenticated=False, receipts=(), archived_ids=(), snapshot=None):
        self.is_authenticated = authenticated
        self.data = snapshot
        self.locale = get_locale("de-de")
        self.offer_periods = {"current": {"valid_from": "2026-12-02"}}
        self.last_successful_fetch = datetime(2026, 12, 2, 9, 30, tzinfo=UTC) if snapshot else None
        self._receipts = list(receipts)
        self._archived_ids = set(archived_ids)
        self.live_calls = 0
        self.delete_calls = 0

    async def async_list_receipts(self):
        self.live_calls += 1
        if not self.is_authenticated and not self._receipts:
            raise PermissionError
        return self._receipts

    async def async_list_archived_receipts(self, *, ensure_auth=True):
        return self._receipts

    async def async_archived_receipt_ids(self):
        return self._archived_ids

    async def async_delete_receipt_archive(self):
        self.delete_calls += 1


def _entry(entry_id="entry-a", *, options=None, profiles=None, coordinator=None):
    return SimpleNamespace(
        entry_id=entry_id,
        title=f"Action {entry_id}",
        data={"hreflang": "de-de", CONF_USER_PROFILES: profiles or []},
        options=options or {},
        runtime_data=coordinator,
    )


def test_old_entries_default_to_visible_panel_and_explicit_false_disables() -> None:
    assert sidebar_panel._is_panel_enabled(SimpleNamespace(options={})) is True
    assert (
        sidebar_panel._is_panel_enabled(SimpleNamespace(options={CONF_ENABLE_SIDEBAR_PANEL: False}))
        is False
    )
    assert (
        sidebar_panel._is_panel_enabled(SimpleNamespace(options={CONF_ENABLE_SIDEBAR_PANEL: True}))
        is True
    )
    assert (
        sidebar_panel._is_panel_enabled(
            SimpleNamespace(options={}, data={CONF_ENABLE_SIDEBAR_PANEL: False})
        )
        is False
    )
    assert (
        sidebar_panel._is_panel_enabled(
            SimpleNamespace(
                options={CONF_ENABLE_SIDEBAR_PANEL: True},
                data={CONF_ENABLE_SIDEBAR_PANEL: False},
            )
        )
        is True
    )


def test_single_panel_is_admin_only_and_removed_after_last_entry(monkeypatch) -> None:
    registered, removed = Mock(), Mock()
    monkeypatch.setattr(sidebar_panel, "async_register_built_in_panel", registered)
    monkeypatch.setattr(sidebar_panel, "async_remove_panel", removed)
    first = _entry(coordinator=object())
    hass = FakeHass([first])

    sidebar_panel.async_update_sidebar_panel(hass)
    assert registered.call_args.kwargs["require_admin"] is True
    assert registered.call_args.kwargs["update"] is False
    assert registered.call_args.kwargs["frontend_url_path"] == "action-eu-discounter"

    second = _entry("entry-b", coordinator=object())
    hass.config_entries._entries.append(second)
    sidebar_panel.async_update_sidebar_panel(hass)
    assert registered.call_args.kwargs["update"] is True

    first.options[CONF_ENABLE_SIDEBAR_PANEL] = False
    second.options[CONF_ENABLE_SIDEBAR_PANEL] = False
    sidebar_panel.async_update_sidebar_panel(hass)
    removed.assert_called_once_with(hass, "action-eu-discounter", warn_if_unknown=False)


def test_panel_aggregates_archived_receipts_and_friendly_profile_names() -> None:
    product = ProductItem(
        "Example lamp",
        "https://www.action.com/de-de/p/3200001/example/",
        article_code="3200001",
        price=4.99,
        is_new=True,
    )
    receipt = DigitalReceiptSummary(
        receipt_id="receipt-1",
        purchase_date=date(2026, 12, 3),
        weekday_label="Donnerstag",
        store_name="Offenbach",
        total_amount=4.99,
        purchase_time="19:45",
        store_postal_code="63069",
        store_city="Offenbach",
        store_street="Odenwaldring 70",
    )
    match = AlertMatch("jeanine", product)
    snapshot = CatalogSnapshot(
        locale=get_locale("de-de"),
        deal_period=compute_weekly_deal_window(datetime(2026, 12, 7, tzinfo=UTC)),
        categories=[CategoryNode("wohnen", "Wohnen", "https://www.action.com/de-de/c/wohnen/")],
        moments=[],
        new_arrivals=[product],
        weekly_deals=[],
        recalls=[],
        stores=[],
        favorites=[],
        user_matches={"jeanine": [match]},
    )
    coordinator = FakeCoordinator(receipts=[receipt], archived_ids={"receipt-1"}, snapshot=snapshot)
    profile = {
        CONF_PROFILE_ID: "jeanine",
        CONF_PROFILE_NICKNAME: "",
        CONF_PROFILE_PERSON: "person.jeanine",
        CONF_PROFILE_CATEGORIES: ["wohnen"],
    }
    person = SimpleNamespace(
        entity_id="person.jeanine",
        name="Jeanine",
        attributes={"friendly_name": "Jeanine"},
    )
    entry = _entry(profiles=[profile], coordinator=coordinator)
    hass = FakeHass([entry], [person])

    result = asyncio.run(async_panel_data(hass))

    assert result["receipts_available"] is True
    assert result["receipts"][0]["purchase_date"] == "2026-12-03"
    assert result["receipts"][0]["archived"] is True
    assert result["entries"][0]["new_arrivals"][0]["is_new"] is True
    assert result["entries"][0]["match_keys"]["entry-a:jeanine"] == ["3200001"]
    assert result["entries"][0]["profiles"][0]["display_name"] == "Jeanine"
    assert coordinator.live_calls == 0

    live_receipts = asyncio.run(async_panel_receipts(hass))
    assert live_receipts[0]["receipt_id"] == "receipt-1"
    assert coordinator.live_calls == 1


def test_panel_bootstrap_includes_diagnostics_and_logs_entry_counts(caplog) -> None:
    snapshot = CatalogSnapshot(
        locale=get_locale("de-de"),
        deal_period=compute_weekly_deal_window(datetime(2026, 12, 7, tzinfo=UTC)),
        categories=[CategoryNode("wohnen", "Wohnen", "https://www.action.com/de-de/c/wohnen/")],
        moments=[],
        new_arrivals=[ProductItem("Neue Lampe", "https://www.action.com/de-de/p/1/lampe", is_new=True)],
        weekly_deals=[ProductItem("Deal Lampe", "https://www.action.com/de-de/p/2/deal", is_weekly_deal=True)],
        recalls=[],
        stores=[],
        favorites=[],
        user_matches={},
    )
    entry = _entry(coordinator=FakeCoordinator(authenticated=True, snapshot=snapshot))

    result = asyncio.run(async_panel_data(FakeHass([entry])))

    assert result["diagnostics"] == {
        "configured_entry_count": 1,
        "loaded_entry_count": 1,
        "pending_entry_count": 0,
        "entry_ids": ["entry-a"],
        "catalog_ready_entries": ["entry-a"],
        "authenticated_entries": ["entry-a"],
        "new_arrival_count": 1,
        "weekly_deal_count": 1,
        "category_count": 1,
        "receipt_count": 0,
    }
    assert "panel bootstrap started: configured=1 loaded=1" in caplog.text
    assert "panel entry entry-a snapshot: catalog_ready=True authenticated=True" in caplog.text
    assert "panel bootstrap completed: entries=1 pending=0" in caplog.text


def test_empty_local_archive_still_exposes_receipt_tab_and_clear_action():
    coordinator = FakeCoordinator(authenticated=False)
    entry = _entry(coordinator=coordinator)

    result = asyncio.run(async_panel_data(FakeHass([entry])))

    assert result["receipts"] == []
    assert result["receipts_available"] is True


def test_disabled_and_unloaded_entries_are_not_in_panel() -> None:
    disabled = _entry(options={CONF_ENABLE_SIDEBAR_PANEL: False}, coordinator=object())
    unloaded = _entry("entry-b", coordinator=None)
    hass = FakeHass([disabled, unloaded])

    result = asyncio.run(async_panel_data(hass))

    assert result["entries"] == []
    assert result["receipts"] == []
    assert result["receipts_available"] is False


def test_catalog_panel_survives_unavailable_local_receipt_database(caplog):
    snapshot = CatalogSnapshot(
        locale=get_locale("de-de"),
        deal_period=compute_weekly_deal_window(datetime(2026, 12, 7, tzinfo=UTC)),
        categories=[],
        moments=[],
        new_arrivals=[],
        weekly_deals=[],
        recalls=[],
        stores=[],
        favorites=[],
        user_matches={},
    )
    coordinator = FakeCoordinator(snapshot=snapshot)
    coordinator.async_list_archived_receipts = AsyncMock(side_effect=OSError("archive unavailable"))
    entry = _entry(coordinator=coordinator)

    result = asyncio.run(async_panel_data(FakeHass([entry])))

    assert len(result["entries"]) == 1
    assert result["entries"][0]["catalog_ready"] is True
    assert result["entries"][0]["updated_at"] == "2026-12-02T09:30:00+00:00"
    assert result["receipts"] == []
    assert "Local receipt archive unavailable" in caplog.text


def test_profile_serializer_keeps_enabled_state_and_defaults_legacy_profiles_to_enabled():
    enabled = panel_api._serialize_profile(
        FakeHass([]),
        {CONF_PROFILE_ID: "on", CONF_PROFILE_ENABLED: True},
        "entry-a",
    )
    disabled = panel_api._serialize_profile(
        FakeHass([]),
        {CONF_PROFILE_ID: "off", CONF_PROFILE_ENABLED: False},
        "entry-a",
    )
    legacy = panel_api._serialize_profile(FakeHass([]), {CONF_PROFILE_ID: "old"}, "entry-a")

    assert enabled["enabled"] is True
    assert disabled["enabled"] is False
    assert legacy["enabled"] is True


def test_panel_bootstrap_exception_is_written_to_log(caplog, monkeypatch):
    from types import SimpleNamespace

    class Request(dict):
        def __init__(self, **values):
            super().__init__(**values)
            self.query = {"action": "bootstrap"}

    request = Request(hass_user=SimpleNamespace(is_admin=True))
    view = panel_api.ActionPanelView(FakeHass([]))
    monkeypatch.setattr(
        panel_api,
        "async_panel_data",
        AsyncMock(side_effect=RuntimeError("fixture bootstrap failure")),
    )

    with pytest.raises(RuntimeError, match="fixture bootstrap failure"):
        asyncio.run(view.get(request))

    assert "Action.com panel bootstrap failed" in caplog.text
    assert "fixture bootstrap failure" in caplog.text


def test_panel_bootstrap_reports_configured_but_not_loaded_entries() -> None:
    payload = asyncio.run(async_panel_data(FakeHass([_entry(coordinator=None)])))

    assert payload["entries"] == []
    assert payload["configured_entry_count"] == 1
    assert payload["pending_entry_count"] == 1
    assert payload["receipts_available"] is False


def test_panel_bootstrap_logs_enabled_entry_without_coordinator(caplog) -> None:
    asyncio.run(async_panel_data(FakeHass([_entry(coordinator=None)])))

    assert "is enabled but has no coordinator" in caplog.text


def test_panel_refresh_without_loaded_entries_returns_actionable_result(caplog, monkeypatch):
    from custom_components.action_eu_discounter.panel_api import ActionPanelView

    monkeypatch.setattr(ActionPanelView, "json", lambda _self, payload: payload, raising=False)
    view = ActionPanelView(FakeHass([_entry(coordinator=None)]))

    result = asyncio.run(view._refresh({}))

    assert result["ok"] is False
    assert result["pending_entries"] == 1
    assert "No enabled Action.com config entry is currently loaded" in result["message"]
    assert "configured=1 loaded=0" in caplog.text


def test_delete_all_clears_archives_for_loaded_and_unloaded_entries(monkeypatch):
    deleted = []

    class FakeArchive:
        def __init__(self, _hass, entry_id):
            self.entry_id = entry_id

        async def async_delete(self):
            deleted.append(self.entry_id)

    monkeypatch.setattr(panel_api, "ReceiptArchive", FakeArchive)
    coordinator = FakeCoordinator()
    loaded = _entry("loaded", coordinator=coordinator)
    unloaded = _entry("unloaded", coordinator=None)
    hass = FakeHass([loaded, unloaded])
    view = panel_api.ActionPanelView(hass)
    monkeypatch.setattr(panel_api.ActionPanelView, "json", lambda _self, value: value)

    result = asyncio.run(view._delete_receipt_archives())

    assert coordinator.delete_calls == 1
    assert deleted == ["unloaded"]
    assert result == {"ok": True, "deleted_archives": 2}


def test_delete_all_reports_archive_failures_to_the_panel(monkeypatch, caplog):
    class BrokenArchive:
        def __init__(self, _hass, _entry_id):
            pass

        async def async_delete(self):
            raise OSError("database is busy")

    monkeypatch.setattr(panel_api, "ReceiptArchive", BrokenArchive)
    monkeypatch.setattr(panel_api.ActionPanelView, "json", lambda _self, value: value)
    view = panel_api.ActionPanelView(FakeHass([_entry("unloaded", coordinator=None)]))

    with pytest.raises(panel_api.web.HTTPInternalServerError) as err:
        asyncio.run(view._delete_receipt_archives())

    assert err.value.text == "Could not clear 1 of 1 receipt archives."
    assert "Failed to delete Action.com receipt archive" in caplog.text
    assert "clear incomplete: failed=1 configured=1" in caplog.text
