"""Tests for the keyword-tag and expandable category tree profile form."""

from __future__ import annotations

import asyncio
import importlib.util
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

try:
    _ha_spec = importlib.util.find_spec("homeassistant")
except ValueError:
    _ha_spec = None
if _ha_spec is None:
    pytest.skip(
        "Home Assistant is installed only in the compatibility job",
        allow_module_level=True,
    )

from homeassistant.helpers import selector

from custom_components.action_eu_discounter.category_selector import ActionCategoryTreeSelector
from custom_components.action_eu_discounter.config_flow import (
    ActionDiscounterConfigFlow,
    ActionDiscounterOptionsFlow,
    _commit_profile,
)
from custom_components.action_eu_discounter.const import (
    CONF_PROFILE_CATEGORIES,
    CONF_PROFILE_ENABLED,
    CONF_PROFILE_INCLUDE_DEALS,
    CONF_PROFILE_KEYWORDS,
    CONF_PROFILE_PERSON,
)
from custom_components.action_eu_discounter.infrastructure.http_client import ActionHttpError


def test_keyword_input_and_all_categories_share_one_scrollable_tree_form(monkeypatch):
    async def run():
        monkeypatch.setattr(
            selector,
            "SelectSelectorMode",
            SimpleNamespace(DROPDOWN="dropdown", LIST="list"),
        )
        monkeypatch.setattr(selector, "SelectSelectorConfig", lambda **values: values)
        monkeypatch.setattr(selector, "SelectSelector", lambda values: values)
        monkeypatch.setattr(
            "custom_components.action_eu_discounter.config_flow.async_register_category_tree",
            AsyncMock(),
        )
        flow = ActionDiscounterConfigFlow()
        flow.hass = SimpleNamespace()
        flow._data = {"hreflang": "de-de"}
        flow._profile_draft = {
            "nickname": "Alex",
            CONF_PROFILE_KEYWORDS: ["wlan"],
            CONF_PROFILE_CATEGORIES: [],
        }
        flow._category_options = AsyncMock(return_value={})
        flow.async_show_form = Mock(return_value="watch-form")

        assert await flow.async_step_profile_watch() == "watch-form"
        schema = flow.async_show_form.call_args.kwargs["data_schema"]
        fields = {key.schema: value for key, value in schema.schema.items()}
        keyword_selector = fields[CONF_PROFILE_KEYWORDS]
        assert keyword_selector["custom_value"] is True
        assert keyword_selector["multiple"] is True
        enabled_key = next(key for key in schema.schema if key.schema == CONF_PROFILE_ENABLED)
        enabled_default = (
            enabled_key.default()
            if callable(enabled_key.default)
            else enabled_key.default
        )
        assert enabled_default is True
        category_key = next(key for key in schema.schema if key.schema == CONF_PROFILE_CATEGORIES)
        category_selector = schema.schema[category_key]
        assert isinstance(category_selector, ActionCategoryTreeSelector)
        assert category_selector.config["options"] == []

    asyncio.run(run())


def test_profile_commit_persists_disabled_state():
    profiles, errors = _commit_profile(
        {"nickname": "Paused", CONF_PROFILE_ENABLED: False},
        [],
    )

    assert errors is None
    assert profiles[0][CONF_PROFILE_ENABLED] is False


def test_person_profile_keeps_custom_actions_when_optional_selector_is_omitted():
    async def run():
        flow = ActionDiscounterConfigFlow()
        existing_action = {
            "action": "notify.all_in_one",
            "data": {"title": "{{ title }}", "message": "{{ message }}"},
        }
        flow._profile_draft = {"notification_actions": [existing_action]}
        flow.async_step_profile_watch = AsyncMock(return_value="watch-form")

        result = await flow.async_step_add_profile({CONF_PROFILE_PERSON: "person.friend"})

        assert result == "watch-form"
        assert flow._profile_draft["notification_actions"] == [existing_action]

    asyncio.run(run())


def test_category_tree_keeps_parents_and_children_in_one_selector(monkeypatch):
    async def run():
        monkeypatch.setattr(
            selector,
            "SelectSelectorMode",
            SimpleNamespace(DROPDOWN="dropdown", LIST="list"),
        )
        monkeypatch.setattr(selector, "SelectSelectorConfig", lambda **values: values)
        monkeypatch.setattr(selector, "SelectSelector", lambda values: values)
        monkeypatch.setattr(
            "custom_components.action_eu_discounter.config_flow.async_register_category_tree",
            AsyncMock(),
        )
        flow = ActionDiscounterConfigFlow()
        flow.hass = SimpleNamespace()
        flow._profile_draft = {
            "nickname": "Alex",
            CONF_PROFILE_CATEGORIES: [],
            CONF_PROFILE_INCLUDE_DEALS: False,
        }
        flow._category_options = AsyncMock(return_value={
            "wohnen": SimpleNamespace(slug="wohnen", name="Wohnen", parent_slug=None),
            "wohnen/bettwasche": SimpleNamespace(
                slug="wohnen/bettwasche", name="Bettwäsche", parent_slug="wohnen"
            ),
            "wohnen/kissen": SimpleNamespace(
                slug="wohnen/kissen", name="Kissen", parent_slug="wohnen"
            ),
            "kuche": SimpleNamespace(slug="kuche", name="Küche", parent_slug=None),
        })
        flow.async_show_form = Mock(return_value="watch-form")

        assert await flow.async_step_profile_watch() == "watch-form"
        schema = flow.async_show_form.call_args.kwargs["data_schema"]
        category_key = next(
            key for key in schema.schema if key.schema == CONF_PROFILE_CATEGORIES
        )
        default = category_key.default
        if callable(default):
            default = default()
        assert default == []
        tree_selector = schema.schema[category_key]
        assert isinstance(tree_selector, ActionCategoryTreeSelector)
        assert tree_selector.config["options"] == [
            {"value": "wohnen", "label": "Wohnen"},
            {"value": "wohnen/bettwasche", "label": "Bettwäsche", "parent": "wohnen"},
            {"value": "wohnen/kissen", "label": "Kissen", "parent": "wohnen"},
            {"value": "kuche", "label": "Küche"},
        ]
        # A parent click is implemented by the selector's checkbox tree and
        # submits the parent plus all descendants as the persisted values.
        assert tree_selector(["wohnen", "wohnen/bettwasche", "wohnen/kissen"]) == [
            "wohnen", "wohnen/bettwasche", "wohnen/kissen"
        ]

    asyncio.run(run())


def test_category_options_reuse_active_catalog_snapshot_without_network(monkeypatch):
    async def run():
        parent = SimpleNamespace(slug="wohnen", name="Wohnen", parent_slug=None)
        child = SimpleNamespace(
            slug="wohnen/bettwasche", name="Bettwäsche", parent_slug="wohnen"
        )
        coordinator = SimpleNamespace(
            locale=SimpleNamespace(hreflang="de-de"),
            data=SimpleNamespace(categories=[parent, child]),
        )
        entry = SimpleNamespace(
            entry_id="action-test",
            data={"hreflang": "de-de"},
            options={},
            runtime_data=coordinator,
        )
        flow = ActionDiscounterOptionsFlow(entry)
        flow.hass = SimpleNamespace(data={})

        result = await flow._category_options()

        assert list(result) == ["wohnen", "wohnen/bettwasche"]
        assert result["wohnen/bettwasche"] is child

    asyncio.run(run())


def test_empty_category_fetch_is_not_cached(monkeypatch):
    async def run():
        discovery = SimpleNamespace(
            get_endpoints=AsyncMock(
                side_effect=[
                    ActionHttpError("temporary outage"),
                    SimpleNamespace(categories=[
                        SimpleNamespace(slug="wohnen", name="Wohnen", parent_slug=None)
                    ]),
                ]
            )
        )
        monkeypatch.setattr(
            "homeassistant.helpers.aiohttp_client.async_get_clientsession",
            lambda hass: object(),
        )
        monkeypatch.setattr(
            "custom_components.action_eu_discounter.infrastructure.sitemap_discovery.SitemapDiscovery",
            lambda _client: discovery,
        )
        flow = ActionDiscounterConfigFlow()
        flow.hass = SimpleNamespace(
            data={},
            config_entries=SimpleNamespace(async_entries=lambda _domain: []),
        )
        flow._data = {"hreflang": "de-de"}

        assert await flow._category_options() == {}
        assert getattr(flow, "_category_cache", None) is None
        assert list(await flow._category_options()) == ["wohnen"]
        assert discovery.get_endpoints.await_count == 2

    asyncio.run(run())


def test_clearing_main_categories_clears_old_child_categories():
    async def run():
        flow = ActionDiscounterConfigFlow()
        flow._profile_draft = {
            CONF_PROFILE_CATEGORIES: ["wohnen/bettwasche"],
            CONF_PROFILE_INCLUDE_DEALS: True,
        }
        flow._finish_profile = AsyncMock(return_value="saved")

        result = await flow.async_step_profile_watch({
            CONF_PROFILE_KEYWORDS: ["wlan"],
            CONF_PROFILE_CATEGORIES: [],
            "product_watch": ["next_week"],
        })

        assert result == "saved"
        assert flow._profile_draft["deal_scope"] == "next_week"
        assert flow._profile_draft[CONF_PROFILE_CATEGORIES] == []
        flow._finish_profile.assert_awaited_once()

    asyncio.run(run())


@pytest.mark.parametrize(("weeks", "scope"), [
    (["current_week"], "current_week"),
    (["next_week"], "next_week"),
    (["current_week", "next_week"], "current_and_next_week"),
    ([], "current_week"),
])
def test_watch_form_saves_weeks_and_preserves_panel_action_data(weeks, scope):
    flow = ActionDiscounterConfigFlow()
    flow._profile_draft = {"nickname": "Test", "notify_data_template": {"title": "{{ title }}"}}
    flow._profile_saved = AsyncMock()
    asyncio.run(flow.async_step_profile_watch({"product_watch": ["new", *weeks]}))
    profile = flow._profiles[0]
    assert profile["deal_scope"] == scope
    assert profile[CONF_PROFILE_INCLUDE_DEALS] == bool(weeks)
    assert profile["notify_data_template"] == {"title": "{{ title }}"}
