"""Tests for the pure helper functions used by the guided config flow.

The config_flow module itself imports Home Assistant (selectors, voluptuous schema with
HA entity types) and cannot be unit-tested without a full HA environment. These tests
cover the framework-independent helpers: the YAML notification template parser and the
profile commit / normalization routine.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
MODULE_PATH = REPO / "custom_components" / "action_eu_discounter" / "config_flow.py"

# The config_flow module imports ``voluptuous`` + ``yaml`` at module load; skip the whole
# module cleanly when either is missing so a bare pytest run (no HA stack installed) still
# exercises the domain + parser tests.
pytest.importorskip("voluptuous")
pytest.importorskip("yaml")


@pytest.fixture(scope="module")
def helpers() -> types.ModuleType:
    """Load ``_parse_notify_data_yaml`` / ``_commit_profile`` without executing HA imports.

    The config_flow module eagerly imports ``homeassistant``; to run tests without HA
    installed we stub the handful of HA names actually referenced at import time.
    """
    for name in (
        "homeassistant",
        "homeassistant.config_entries",
        "homeassistant.core",
        "homeassistant.data_entry_flow",
        "homeassistant.helpers",
        "homeassistant.helpers.selector",
    ):
        sys.modules.setdefault(name, types.ModuleType(name))

    ha_config_entries = sys.modules["homeassistant.config_entries"]

    class _ConfigFlow:
        def __init_subclass__(cls, **_kw):
            pass

    class _OptionsFlow:
        pass

    class _ConfigEntry:
        pass

    ha_config_entries.ConfigFlow = _ConfigFlow
    ha_config_entries.OptionsFlow = _OptionsFlow
    ha_config_entries.ConfigEntry = _ConfigEntry

    ha_core = sys.modules["homeassistant.core"]
    ha_core.callback = lambda func: func

    ha_data_entry_flow = sys.modules["homeassistant.data_entry_flow"]
    ha_data_entry_flow.FlowResult = dict

    ha_selector = sys.modules["homeassistant.helpers.selector"]

    class _Stub:
        def __init__(self, *_args, **_kwargs):
            pass

        def __call__(self, value):
            return value

    class _Selector:
        CONFIG_SCHEMA = staticmethod(lambda config: config or {})

        def __class_getitem__(cls, _item):
            return cls

        def __init__(self, config=None):
            self.config = self.CONFIG_SCHEMA(config)

        def __call__(self, value):
            return value

        def serialize(self):
            return {self.selector_type: self.config}

    class _SelectorRegistry(dict):
        def register(self, key):
            def decorator(selector_class):
                self[key] = selector_class
                return selector_class

            return decorator

    for attr in (
        "SelectOptionDict",
        "SelectSelector",
        "SelectSelectorConfig",
        "SelectSelectorMode",
        "EntitySelector",
        "EntitySelectorConfig",
        "TextSelector",
        "TextSelectorConfig",
        "TextSelectorType",
    ):
        setattr(ha_selector, attr, _Stub)
    ha_selector.Selector = _Selector
    ha_selector.SELECTORS = _SelectorRegistry()

    # Also stub the integration package root so relative imports resolve.
    for name, rel in (
        ("custom_components", "custom_components"),
        (
            "custom_components.action_eu_discounter",
            "custom_components/action_eu_discounter",
        ),
    ):
        if name not in sys.modules:
            stub = types.ModuleType(name)
            stub.__path__ = [str(REPO / rel)]
            sys.modules[name] = stub

    spec = importlib.util.spec_from_file_location(
        "custom_components.action_eu_discounter.config_flow", MODULE_PATH
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_parse_notify_data_empty_returns_empty_dict(helpers: types.ModuleType) -> None:
    assert helpers._parse_notify_data_yaml("") == {}
    assert helpers._parse_notify_data_yaml("   \n  ") == {}


def test_parse_notify_data_maps_values_to_strings(helpers: types.ModuleType) -> None:
    parsed = helpers._parse_notify_data_yaml(
        'title: "{{ title }}"\nmessage: "{{ message }}"\npriority: high'
    )
    assert parsed == {
        "title": "{{ title }}",
        "message": "{{ message }}",
        "priority": "high",
    }


def test_parse_notify_data_rejects_non_mapping(helpers: types.ModuleType) -> None:
    with pytest.raises(ValueError, match="mapping"):
        helpers._parse_notify_data_yaml("- just-a-list")


def test_parse_notify_data_rejects_invalid_yaml(helpers: types.ModuleType) -> None:
    with pytest.raises(ValueError, match="Invalid YAML"):
        helpers._parse_notify_data_yaml('title: "unclosed\nmessage: ok')


def test_commit_profile_requires_nickname_or_person(helpers: types.ModuleType) -> None:
    bucket, errors = helpers._commit_profile({}, [])
    assert bucket == []
    assert errors == {"base": "profile_needs_identity"}


def test_commit_profile_normalizes_lists_and_slug(helpers: types.ModuleType) -> None:
    bucket, errors = helpers._commit_profile(
        {
            "nickname": "Alex P.",
            "keywords": "lsc, battletron , ",
            "categories": "multimedia,essen--trinken",
            "notify_service": "notify.mobile_app_alex",
            "notify_data_template": 'title: "{{ title }}"\nmessage: "{{ message }}"',
        },
        [],
    )
    assert errors is None
    assert len(bucket) == 1
    profile = bucket[0]
    assert profile["profile_id"] == "alex_p."
    assert profile["nickname"] == "Alex P."
    assert profile["keywords"] == ["lsc", "battletron"]
    assert profile["categories"] == ["multimedia", "essen--trinken"]
    assert profile["notify_service"] == "notify.mobile_app_alex"
    assert "title" in profile["notify_data_template"]


def test_commit_profile_second_submit_replaces_existing_entry(
    helpers: types.ModuleType,
) -> None:
    bucket, _ = helpers._commit_profile({"nickname": "Alex"}, [])
    assert bucket[0]["keywords"] == []
    bucket, _ = helpers._commit_profile(
        {"nickname": "Alex", "keywords": "lsc"}, bucket
    )
    assert len(bucket) == 1
    assert bucket[0]["keywords"] == ["lsc"]


def test_commit_profile_rejects_malformed_notify_template(
    helpers: types.ModuleType,
) -> None:
    bucket, errors = helpers._commit_profile(
        {"nickname": "Alex", "notify_data_template": "- bad"},
        [],
    )
    assert bucket == []
    assert errors == {"notify_data_template": "invalid_yaml"}


def test_login_url_falls_back_to_default_path(helpers: types.ModuleType) -> None:
    # Known locale returns its localized slug.
    assert helpers._login_url("de-de").endswith("/de-de/anmelden/")
    # Unknown locale still returns a reasonable URL instead of crashing.
    # Unknown locale resolves via get_locale fallback (de-de).
    assert helpers._login_url("xx-yy").endswith("/de-de/anmelden/")


def test_account_menu_lists_only_supported_login_methods(helpers):
    """Expose only direct HTTPS POST and explicitly supplied session-cookie login."""
    import asyncio
    from unittest.mock import AsyncMock, Mock

    flow = helpers.ActionDiscounterConfigFlow()
    flow._async_config_translations = AsyncMock(return_value={})
    flow.async_show_menu = Mock()

    asyncio.run(flow.async_step_account())

    result = flow.async_show_menu.call_args.kwargs
    assert result["step_id"] == "account"
    assert list(result["menu_options"]) == ["direct_password", "login", "settings"]
    assert result["menu_options"]["login"] == "🍪 Session cookie"


@pytest.mark.parametrize("valid", [False, True])
def test_session_cookie_setup_verifies_receipt_access(helpers, monkeypatch, valid):
    import asyncio
    from unittest.mock import AsyncMock, Mock

    monkeypatch.setattr(helpers.selector.TextSelectorType, "PASSWORD", "password", raising=False)
    flow = helpers.ActionDiscounterConfigFlow()
    flow.hass = object()
    flow._data = {"hreflang": "de-de"}
    flow._async_save_account = AsyncMock()
    flow._async_config_translations = AsyncMock(return_value={})
    flow.async_show_form = Mock()
    verify = AsyncMock(return_value=valid)
    monkeypatch.setattr(helpers, "_validate_cookie", verify)

    asyncio.run(flow.async_step_login({"session_cookie": "  test=value  "}))

    verify.assert_awaited_once_with(flow.hass, "de-de", "test=value")
    if valid:
        flow._async_save_account.assert_awaited_once_with({"session_cookie": "test=value"})
    else:
        flow._async_save_account.assert_not_awaited()
        assert flow.async_show_form.call_args.kwargs["errors"]["base"]


@pytest.mark.parametrize("cookie", ["", "legacy-session"])
def test_cookie_replacement_is_removed_from_options(helpers, cookie):
    """Session-cookie replacement is no longer offered in config-entry options."""
    import asyncio
    from unittest.mock import Mock

    entry = types.SimpleNamespace(data={"session_cookie": cookie}, options={})
    flow = helpers.ActionDiscounterOptionsFlow(entry)
    flow.async_show_menu = Mock()

    asyncio.run(flow.async_step_init())

    assert "login" not in flow.async_show_menu.call_args.kwargs["menu_options"]
