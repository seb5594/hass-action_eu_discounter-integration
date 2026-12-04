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


@pytest.mark.parametrize(
    ("supervised", "menu_options"),
    [
        (True, ["direct_password", "website_password", "login", "browser", "settings"]),
        (False, ["direct_password", "website_password", "login", "settings"]),
    ],
)
def test_account_menu_lists_direct_password_first(helpers, supervised, menu_options):
    """Put the direct-POST sign-in first; keep the worker-based path right after."""
    import asyncio
    from unittest.mock import AsyncMock, Mock

    flow = helpers.ActionDiscounterConfigFlow()
    flow.hass = types.SimpleNamespace(
        config=types.SimpleNamespace(components={"hassio"} if supervised else set())
    )
    flow._async_oauth_implementations = AsyncMock(return_value={"action": object()})
    flow._async_config_translations = AsyncMock(return_value={})
    flow.async_show_menu = Mock()

    asyncio.run(flow.async_step_account())

    result = flow.async_show_menu.call_args.kwargs
    assert result["step_id"] == "account"
    assert list(result["menu_options"]) == menu_options
    assert result["menu_options"]["login"] == "🍪 Session cookie"
    flow._async_oauth_implementations.assert_not_awaited()


def test_first_login_uses_action_oauth_through_helper(helpers):
    """The primary login opens Action directly on the device running Home Assistant."""
    import asyncio
    from unittest.mock import AsyncMock, Mock

    flow = helpers.ActionDiscounterConfigFlow()
    context = (object(), object())
    flow._browser_helper_context = Mock(return_value=context)
    flow._async_start_oauth = AsyncMock(return_value={"type": "external", "url": "https://action.example/login"})

    result = asyncio.run(flow.async_step_dynamic_browser_helper())

    assert result["url"] == "https://action.example/login"
    flow._async_start_oauth.assert_awaited_once_with(
        "dynamic_browser_helper", None, browser_helper=context
    )


def test_first_login_explains_missing_helper_without_desktop_pairing(helpers):
    """A missing helper returns to setup with its actual prerequisite error."""
    import asyncio
    from unittest.mock import Mock

    flow = helpers.ActionDiscounterConfigFlow()
    flow._browser_helper_context = Mock(return_value=None)
    flow._oauth_problem = Mock(return_value={"type": "form", "error": "browser_helper_unavailable"})

    result = asyncio.run(flow.async_step_dynamic_browser_helper())

    assert result["error"] == "browser_helper_unavailable"
    flow._oauth_problem.assert_called_once_with("browser_helper_unavailable", return_to_menu=True)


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
def test_cookie_option_is_available_only_for_existing_cookie_sessions(helpers, cookie):
    """Users can maintain a legacy session without offering it as a new login path."""
    import asyncio
    from unittest.mock import Mock

    entry = types.SimpleNamespace(data={"session_cookie": cookie}, options={})
    flow = helpers.ActionDiscounterOptionsFlow(entry)
    flow.async_show_menu = Mock()

    asyncio.run(flow.async_step_init())

    assert ("login" in flow.async_show_menu.call_args.kwargs["menu_options"]) == bool(cookie)


@pytest.mark.parametrize("valid", [False, True])
def test_browser_session_is_saved_only_after_receipt_verification(helpers, monkeypatch, valid):
    """Keep the current login until the newly authorized session has receipt access."""
    import asyncio
    from unittest.mock import AsyncMock, Mock

    flow = helpers.ActionDiscounterConfigFlow()
    flow._data = {"hreflang": "de-de"}
    flow._browser_url = "/hassio/ingress/test_chromium"
    flow._browser_login = types.SimpleNamespace(
        closed=False,
        receipt_cookies=AsyncMock(return_value="test=value"),
        close=AsyncMock(),
    )
    flow.async_show_form = Mock()
    flow._async_save_account = AsyncMock()
    flow._async_config_translations = AsyncMock(return_value={})
    verify = AsyncMock(return_value=valid)
    monkeypatch.setattr(helpers, "_validate_cookie", verify)
    flow.hass = object()

    asyncio.run(flow.async_step_browser_finish({}))

    verify.assert_awaited_once_with(flow.hass, "de-de", "test=value")
    if valid:
        flow._async_save_account.assert_awaited_once_with({"session_cookie": "test=value"})
        flow._browser_login.close.assert_awaited_once()
    else:
        flow._async_save_account.assert_not_awaited()
        flow._browser_login.close.assert_not_awaited()
        assert flow.async_show_form.call_args.kwargs["errors"] == {
            "base": "Finish signing in in Chromium and try again."
        }

@pytest.mark.parametrize(
    ("option", "value", "error"),
    [
        ("CHROMIUM_REMOTE_DEBUGGING", "0", "browser_addon_debugging"),
        ("WEB_AUTHENTICATION", "0", "browser_addon_web_auth"),
        ("WEB_AUTHENTICATION_USERNAME", "", "browser_addon_web_auth"),
        ("WEB_AUTHENTICATION_PASSWORD", "", "browser_addon_web_auth"),
        ("CHROMIUM_REMOTE_DEBUGGING", 1, None),
    ],
)
def test_chromium_configuration_identifies_the_setting(helpers, option, value, error):
    addon = types.SimpleNamespace(
        options={
            "CHROMIUM_REMOTE_DEBUGGING": "1",
            "WEB_AUTHENTICATION": "1",
            "WEB_AUTHENTICATION_USERNAME": "test",
            "WEB_AUTHENTICATION_PASSWORD": "test",
        },
        network={"9222/tcp": None},
        ingress=True,
    )
    addon.options[option] = value

    assert helpers._chromium_configuration_error(addon) == error


@pytest.mark.parametrize(
    ("helper_ready", "reason"),
    [(False, "browser_helper_unavailable"), (True, "oauth_missing_credentials")],
)
def test_browser_helper_prerequisite_returns_to_reconfigure(
    helpers, monkeypatch, helper_ready, reason
):
    """Explain unavailable prerequisites and let the user choose another method."""
    import asyncio
    from unittest.mock import AsyncMock, Mock

    monkeypatch.setattr(helpers.config_entries, "SOURCE_RECONFIGURE", "reconfigure", raising=False)
    flow = helpers.ActionDiscounterConfigFlow()
    flow.source = "reconfigure"
    flow._browser_helper_context = Mock(
        return_value=(object(), object()) if helper_ready else None
    )
    flow._async_oauth_implementations = AsyncMock(return_value={})
    flow.async_show_form = Mock()
    flow.async_step_reconfigure = AsyncMock()

    asyncio.run(flow.async_step_oauth())
    flow.async_show_form.assert_called_once_with(step_id="oauth_problem", errors={"base": reason})

    asyncio.run(flow.async_step_oauth_problem({}))
    flow.async_step_reconfigure.assert_awaited_once()


@pytest.mark.parametrize("submitted,valid,interactive,next_step", [
    (True, True, True, "website_verified"),
    (True, False, True, "website_interactive"),
    (False, False, True, "website_interactive"),
    (False, False, False, "website_retry"),
])
def test_website_password_verifies_or_hands_over_same_window(
    helpers, monkeypatch, submitted, valid, interactive, next_step
):
    import asyncio
    from unittest.mock import AsyncMock, Mock
    from custom_components.action_eu_discounter.infrastructure import sitemap_discovery

    client = types.ModuleType("homeassistant.helpers.aiohttp_client")
    client.async_get_clientsession = Mock()
    monkeypatch.setitem(sys.modules, client.__name__, client)
    url = "https://www.action.com/de-de/anmelden/"
    monkeypatch.setattr(sitemap_discovery, "discover_login_url", AsyncMock(return_value=url))
    window = types.SimpleNamespace(closed=False, submit_password=AsyncMock(return_value=submitted),
                                  receipt_cookies=AsyncMock(return_value="ticket=fixture"), close=AsyncMock())
    factory = AsyncMock(return_value=window)
    monkeypatch.setattr(helpers.BrowserLogin, "worker" if interactive else "local", factory)
    monkeypatch.setattr(helpers.asyncio, "sleep", AsyncMock())
    verify = AsyncMock(return_value=valid)
    monkeypatch.setattr(helpers, "_validate_cookie", verify)
    flow = helpers.ActionDiscounterConfigFlow()
    flow._data = {"hreflang": "de-de"}
    flow.hass = object()
    backend = ("worker", "owner", "/hassio/ingress/demo") if interactive else ("local", "chromium", None)
    step, cookie = asyncio.run(flow._website_sign_in(backend, "tester@example.invalid", "demo"))
    assert step == next_step
    assert cookie == ("ticket=fixture" if valid else None)
    window.submit_password.assert_awaited_once_with(url, "tester@example.invalid", "demo")
    assert window.close.await_count == int(next_step != "website_interactive")
    assert flow._browser_login is window
    assert flow._data == {"hreflang": "de-de"}
    if submitted:
        verify.assert_awaited_once_with(flow.hass, "de-de", "ticket=fixture")
    else:
        verify.assert_not_awaited()


def test_browser_helper_ignores_non_provider_callback(helpers):
    """A flow form submission cannot provide OAuth callback data."""
    import asyncio
    from unittest.mock import Mock

    flow = helpers.ActionDiscounterConfigFlow()
    flow._browser_helper_attempt = Mock(panel_url="/dynamic-browser-helper")
    flow._browser_helper_attempt.is_waiting.return_value = True
    flow._browser_helper_attempt.accepts_callback.return_value = False
    flow.async_external_step = Mock()
    flow.async_external_step_done = Mock()

    asyncio.run(flow.async_step_dynamic_browser_callback({"code": "untrusted"}))

    assert flow._oauth_callback is None
    flow.async_external_step.assert_called_once_with(
        step_id="dynamic_browser_callback", url="/dynamic-browser-helper"
    )
    flow.async_external_step_done.assert_not_called()


def test_browser_helper_does_not_save_unverified_account(helpers):
    """Provider verification alone is insufficient without the bound helper result."""
    import asyncio
    from unittest.mock import AsyncMock, Mock

    flow = helpers.ActionDiscounterConfigFlow()
    flow._browser_helper_attempt = types.SimpleNamespace(
        verify=AsyncMock(return_value="browser_helper_account_mismatch")
    )
    flow._oauth_callback = {"code": "received"}
    flow._async_save_account = AsyncMock()
    flow._oauth_problem = Mock()

    asyncio.run(flow.async_step_oauth_complete())

    assert flow._oauth_callback is None
    flow._async_save_account.assert_not_awaited()
    flow._oauth_problem.assert_called_once_with("browser_helper_account_mismatch")
