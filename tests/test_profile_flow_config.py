"""Tests for the keyword-tag and cascading category profile steps."""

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

from custom_components.action_eu_discounter.config_flow import (
    _PROFILE_CATEGORY_ROOTS,
    _PROFILE_CATEGORY_ROOTS_INITIAL,
    ActionDiscounterConfigFlow,
    _commit_profile,
)
from custom_components.action_eu_discounter.const import (
    CONF_PROFILE_CATEGORIES,
    CONF_PROFILE_ENABLED,
    CONF_PROFILE_INCLUDE_DEALS,
    CONF_PROFILE_KEYWORDS,
    CONF_PROFILE_PERSON,
)


def test_keyword_input_is_a_tag_selector_and_categories_are_separate_steps(monkeypatch):
    async def run():
        monkeypatch.setattr(
            selector,
            "SelectSelectorMode",
            SimpleNamespace(DROPDOWN="dropdown", LIST="list"),
        )
        monkeypatch.setattr(selector, "SelectSelectorConfig", lambda **values: values)
        monkeypatch.setattr(selector, "SelectSelector", lambda values: values)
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
        category_key = next(key for key in schema.schema if key.schema == _PROFILE_CATEGORY_ROOTS)
        category_options = schema.schema[category_key]["options"]
        assert [item["value"] for item in category_options] == []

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


def test_selecting_a_main_category_preselects_its_subcategories(monkeypatch):
    async def run():
        monkeypatch.setattr(
            selector,
            "SelectSelectorMode",
            SimpleNamespace(DROPDOWN="dropdown", LIST="list"),
        )
        monkeypatch.setattr(selector, "SelectSelectorConfig", lambda **values: values)
        monkeypatch.setattr(selector, "SelectSelector", lambda values: values)
        flow = ActionDiscounterConfigFlow()
        flow.hass = SimpleNamespace()
        flow._profile_draft = {
            "nickname": "Alex",
            CONF_PROFILE_CATEGORIES: [],
            _PROFILE_CATEGORY_ROOTS: ["wohnen"],
            _PROFILE_CATEGORY_ROOTS_INITIAL: [],
            CONF_PROFILE_INCLUDE_DEALS: False,
        }
        flow._category_options = AsyncMock(return_value={
            "wohnen": SimpleNamespace(slug="wohnen", name="Wohnen"),
            "wohnen/bettwasche": SimpleNamespace(
                slug="wohnen/bettwasche", name="Bettwäsche"
            ),
            "wohnen/kissen": SimpleNamespace(slug="wohnen/kissen", name="Kissen"),
            "kuche": SimpleNamespace(slug="kuche", name="Küche"),
        })
        flow.async_show_form = Mock(return_value="category-form")

        assert await flow.async_step_profile_categories() == "category-form"
        schema = flow.async_show_form.call_args.kwargs["data_schema"]
        category_key = next(
            key for key in schema.schema if key.schema == CONF_PROFILE_CATEGORIES
        )
        default = category_key.default
        if callable(default):
            default = default()
        assert default == [
            "wohnen", "wohnen/bettwasche", "wohnen/kissen"
        ]
        selector_config = schema.schema[category_key]
        assert [item["value"] for item in selector_config["options"]] == [
            "wohnen", "wohnen/bettwasche", "wohnen/kissen"
        ]

    asyncio.run(run())


def test_clearing_main_categories_clears_old_child_categories():
    async def run():
        flow = ActionDiscounterConfigFlow()
        flow._profile_draft = {
            CONF_PROFILE_CATEGORIES: ["wohnen/bettwasche"],
            CONF_PROFILE_INCLUDE_DEALS: True,
        }
        flow.async_step_profile_weeks = AsyncMock(return_value="weeks-form")

        result = await flow.async_step_profile_watch({
            CONF_PROFILE_KEYWORDS: ["wlan"],
            _PROFILE_CATEGORY_ROOTS: [],
            "product_watch": ["deals"],
        })

        assert result == "weeks-form"
        assert flow._profile_draft[CONF_PROFILE_CATEGORIES] == []
        flow.async_step_profile_weeks.assert_awaited_once()

    asyncio.run(run())
