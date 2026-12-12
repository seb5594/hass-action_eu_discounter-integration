"""Options-flow regression tests for panel access and grouped product alerts."""

from __future__ import annotations

import pytest

pytest.importorskip("homeassistant")

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from custom_components.action_eu_discounter.config_flow import (
    ActionDiscounterConfigFlow,
    ActionDiscounterOptionsFlow,
)
from custom_components.action_eu_discounter.const import (
    CONF_ENABLE_SIDEBAR_PANEL,
    CONF_HREFLANG,
    CONF_MAX_STORES,
    CONF_PROFILE_ID,
    CONF_PROFILE_NICKNAME,
    CONF_PROFILE_PERSON,
    CONF_SESSION_COOKIE,
    CONF_STORE_RADIUS_KM,
    CONF_USER_PROFILES,
    CONF_USERNAME,
)


def _flow(profiles=()):
    entry = SimpleNamespace(
        data={},
        options={CONF_USER_PROFILES: list(profiles)},
    )
    return ActionDiscounterOptionsFlow(entry)


def test_options_menu_removes_cookie_replace_and_groups_profile_actions():
    flow = _flow()
    flow.async_show_menu = Mock(return_value="menu")

    assert asyncio.run(flow.async_step_init()) == "menu"
    assert flow.async_show_menu.call_args.kwargs["menu_options"] == [
        "settings",
        "product_alerts",
    ]

    assert asyncio.run(flow.async_step_product_alerts()) == "menu"
    assert flow.async_show_menu.call_args.kwargs["step_id"] == "product_alerts"
    assert flow.async_show_menu.call_args.kwargs["menu_options"] == [
        "add_profile",
        "edit_profile",
        "remove_profile",
    ]


def test_panel_option_defaults_on_for_existing_entries_and_can_be_disabled():
    flow = _flow()
    flow.async_show_form = Mock(return_value="form")
    assert asyncio.run(flow.async_step_settings()) == "form"
    schema = flow.async_show_form.call_args.kwargs["data_schema"]
    panel_field = next(key for key in schema.schema if key.schema == CONF_ENABLE_SIDEBAR_PANEL)
    default = panel_field.default
    if callable(default):
        default = default()
    assert default is True

    flow.async_create_entry = Mock(return_value="saved")
    result = asyncio.run(
        flow.async_step_settings(
            {
                CONF_STORE_RADIUS_KM: 25,
                CONF_MAX_STORES: 5,
                CONF_ENABLE_SIDEBAR_PANEL: False,
            }
        )
    )
    assert result == "saved"
    assert flow.async_create_entry.call_args.kwargs["data"][CONF_ENABLE_SIDEBAR_PANEL] is False


def test_new_config_entry_can_disable_sidebar_during_initial_setup():
    flow = ActionDiscounterConfigFlow()
    flow._data = {"hreflang": "de-de"}
    flow.async_show_form = Mock(return_value="form")
    assert asyncio.run(flow.async_step_settings()) == "form"
    schema = flow.async_show_form.call_args.kwargs["data_schema"]
    panel_field = next(key for key in schema.schema if key.schema == CONF_ENABLE_SIDEBAR_PANEL)
    default = panel_field.default
    if callable(default):
        default = default()
    assert default is True

    flow._create_action_entry = AsyncMock(return_value="created")
    result = asyncio.run(
        flow.async_step_settings(
            {
                CONF_STORE_RADIUS_KM: 25,
                CONF_MAX_STORES: 5,
                CONF_ENABLE_SIDEBAR_PANEL: False,
            }
        )
    )
    assert result == "created"
    assert flow._data[CONF_ENABLE_SIDEBAR_PANEL] is False


def test_product_alert_notifications_require_explicit_opt_in(monkeypatch):
    monkeypatch.setattr(
        "custom_components.action_eu_discounter.config_flow.async_register_category_tree",
        AsyncMock(),
    )
    flow = ActionDiscounterConfigFlow()
    flow.hass = SimpleNamespace()
    flow._profile_draft = {}
    flow._data = {"hreflang": "de-de"}
    flow._category_options = AsyncMock(return_value={})
    flow.async_show_form = Mock(return_value="form")

    assert asyncio.run(flow.async_step_profile_watch()) == "form"
    schema = flow.async_show_form.call_args.kwargs["data_schema"]
    notify_field = next(key for key in schema.schema if key.schema == "auto_notify")
    default = notify_field.default
    if callable(default):
        default = default()
    assert default is False


def test_options_relogin_updates_private_cookie_that_setup_reads(monkeypatch):
    from custom_components.action_eu_discounter import config_flow

    saved = {}
    credential_store = SimpleNamespace(
        async_load=AsyncMock(return_value={
            "username": "old@example.com",
            "password": "kept-private",
            "session_cookie": "stale=session",
        }),
        async_save=AsyncMock(side_effect=lambda value: saved.update(value)),
        async_remove=AsyncMock(),
    )
    monkeypatch.setattr(config_flow, "create_store", Mock(return_value=credential_store))
    monkeypatch.setattr(config_flow, "_validate_cookie", AsyncMock(return_value=True))
    entry = SimpleNamespace(
        entry_id="entry-id",
        unique_id="account-id",
        data={CONF_HREFLANG: "de-de"},
        options={},
    )
    flow = ActionDiscounterOptionsFlow(entry)
    flow.hass = object()
    flow.async_create_entry = Mock(return_value="saved-options")

    result = asyncio.run(flow.async_step_login({
        CONF_USERNAME: "new@example.com",
        CONF_SESSION_COOKIE: "fresh=session",
    }))

    assert result == "saved-options"
    credential_store.async_save.assert_awaited_once_with({
        "username": "new@example.com",
        "password": "kept-private",
        "session_cookie": "fresh=session",
    })
    options = flow.async_create_entry.call_args.kwargs["data"]
    assert options[CONF_SESSION_COOKIE] == "fresh=session"
    assert saved["session_cookie"] == "fresh=session"


def test_profile_choices_use_friendly_person_name():
    flow = _flow(
        [
            {
                CONF_PROFILE_ID: "person_profile",
                CONF_PROFILE_NICKNAME: "",
                CONF_PROFILE_PERSON: "person.jeanine",
            }
        ]
    )
    flow.hass = SimpleNamespace(
        states=SimpleNamespace(
            get=lambda _entity_id: SimpleNamespace(
                name="Jeanine",
                attributes={"friendly_name": "Jeanine Example"},
            )
        )
    )

    assert flow._profile_options() == [{"value": "person_profile", "label": "Jeanine Example"}]
