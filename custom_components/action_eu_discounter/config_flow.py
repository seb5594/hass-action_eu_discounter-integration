"""ConfigFlow and OptionsFlow for Action Discounter.

The UI walks the user through four steps:

1. **Storefront** (``async_step_user``) - pick the regional Action storefront, auto-detected
   from ``zone.home`` coordinates / HA core country / time zone.
2. **Account** (``async_step_account``) - branch into a guided login or continue without an
   account (basic features remain fully functional without one).
3. **Login** (``async_step_login`` or ``async_step_browser``) - verify an Action web
   session before connecting one account per config entry.
4. **Settings & profiles** (``async_step_settings`` -> ``async_step_add_profile``) - radius,
   max stores, then an iterative profile loop. Each profile has a nickname, optional
   ``person`` entity, keyword / category watch list and an optional custom notification
   channel (service name + YAML data template supporting ``{{ title }}`` and
   ``{{ message }}`` variables).
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from hashlib import sha256
from typing import Any

import voluptuous as vol
import yaml
from aiohttp import ClientError
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_COUNTRY_CODE,
    CONF_HREFLANG,
    CONF_MAX_STORES,
    CONF_PASSWORD,
    CONF_PROFILE_CATEGORIES,
    CONF_PROFILE_DEAL_SCOPE,
    CONF_PROFILE_ID,
    CONF_PROFILE_INCLUDE_DEALS,
    CONF_PROFILE_INCLUDE_NEW,
    CONF_PROFILE_KEYWORDS,
    CONF_PROFILE_NICKNAME,
    CONF_PROFILE_NOTIFY_DATA,
    CONF_PROFILE_NOTIFY_SERVICE,
    CONF_PROFILE_PERSON,
    CONF_SESSION_COOKIE,
    CONF_STORE_RADIUS_KM,
    CONF_USER_PROFILES,
    CONF_USERNAME,
    DEAL_SCOPE_CURRENT,
    DEAL_SCOPE_CURRENT_AND_NEXT,
    DEFAULT_MAX_STORES,
    DEFAULT_STORE_RADIUS_KM,
    DOMAIN,
)
from .infrastructure.browser_login import (
    ADDON_REPOSITORY_URL,
    ADDON_URL,
    BrowserLogin,
    BrowserLoginError,
)
from .infrastructure.locale_registry import (
    LOCALE_REGISTRY,
    get_locale,
    resolve_hreflang_from_context,
)

_LOGGER = logging.getLogger(__name__)

# Keep direct OAuth enrollment paused; the helper requires an approved Action client.
_OAUTH_SETUP_ENABLED = False

WORKER_REPO = "https://github.com/seb5594/hass-dynamic_browser_helper-integration"
# Keep the Supervisor app channel separate from the helper's HACS integration.
WORKER_INSTALL = (
    "https://my.home-assistant.io/redirect/supervisor_add_addon_repository/"
    "?repository_url=https%3A%2F%2Fgithub.com%2Fseb5594%2F"
    "hass-dynamic_browser_helper-integration%23login-browser"
)

DESKTOP_COMPANION_URL = (
    "https://github.com/seb5594/hass-action_eu_discounter-integration/tree/main/worker"
)

LOGIN_HELPER_URL = (
    "https://seb5594.github.io/hass-action_eu_discounter-integration/login-helper/"
)

# Localized paths to ``my Action`` are not predictable per market, so we always link users
# to the storefront's root login URL; the English instructions are kept concise and work
# for every market because the browser's devtools layout does not vary.
LOGIN_PATH_BY_HREFLANG: dict[str, str] = {
    "cs-cz": "prihlasit/",
    "de-at": "anmelden/",
    "de-ch": "anmelden/",
    "de-de": "anmelden/",
    "es-es": "iniciar-sesion/",
    "fr-be": "connexion/",
    "fr-ch": "connexion/",
    "fr-fr": "connexion/",
    "fr-lu": "connexion/",
    "it-ch": "accesso/",
    "it-it": "accesso/",
    "nl-be": "inloggen/",
    "nl-nl": "inloggen/",
    "pl-pl": "zaloguj-sie/",
    "pt-pt": "iniciar-sessao/",
    "ro-ro": "autentificare/",
    "sk-sk": "prihlasenie/",
    "hr-hr": "prijava/",
    "sl-si": "prijava/",
    "bg-bg": "vhod/",
}


def _locale_options() -> list[selector.SelectOptionDict]:
    """Build selectable dropdown options for all 20 Action hrefLang storefronts."""
    return [
        selector.SelectOptionDict(
            value=loc.hreflang,
            label=f"{loc.country_name} ({loc.hreflang})",
        )
        for loc in sorted(LOCALE_REGISTRY.values(), key=lambda item: item.country_name)
    ]


def _deal_scope_options() -> list[selector.SelectOptionDict]:
    """Current-week vs. current+next-week selector options."""
    return [
        selector.SelectOptionDict(value=DEAL_SCOPE_CURRENT, label="Current week only"),
        selector.SelectOptionDict(
            value=DEAL_SCOPE_CURRENT_AND_NEXT, label="Current and next week"
        ),
    ]


def _chromium_configuration_error(addon) -> str | None:
    """Identify the first Chromium setting that prevents an interactive login."""
    options = addon.options
    if str(options.get("CHROMIUM_REMOTE_DEBUGGING")) != "1":
        return "browser_addon_debugging"
    if (
        str(options.get("WEB_AUTHENTICATION")) != "1"
        or not options.get("WEB_AUTHENTICATION_USERNAME")
        or not options.get("WEB_AUTHENTICATION_PASSWORD")
    ):
        return "browser_addon_web_auth"
    if (addon.network or {}).get("9222/tcp") is not None:
        return "browser_addon_port"
    if not addon.ingress:
        return "browser_addon_ingress"
    return None


_ACCOUNT_ERROR_FALLBACK = {
    "invalid_session": "The Action session could not be verified. Sign in again and check receipt access.",
    "browser_addon_missing": "Install and start Mincka's Chromium add-on.",
    "browser_addon_debugging": "Set CHROMIUM_REMOTE_DEBUGGING to 1 and restart Chromium.",
    "browser_addon_web_auth": (
        "Set WEB_AUTHENTICATION to 1, set WEB_AUTHENTICATION_USERNAME and "
        "WEB_AUTHENTICATION_PASSWORD, then restart Chromium."
    ),
    "browser_addon_port": "Disable the host mapping for 9222/tcp under Chromium → Network.",
    "browser_addon_ingress": "Chromium must have its Home Assistant web interface enabled.",
    "browser_unavailable": "Could not connect to Chromium. Check its configuration and restart it.",
    "browser_busy": "An Action browser sign-in is already in progress.",
    "browser_session_invalid": "Finish signing in in Chromium and try again.",
}


async def _validate_cookie(hass, hreflang: str, cookie: str) -> bool:
    """Check receipt access before persisting the explicitly supplied session."""
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    from .infrastructure.auth_gateway import ActionWebAuthGateway
    from .infrastructure.http_client import ActionHttpClient

    gateway = ActionWebAuthGateway(ActionHttpClient(async_get_clientsession(hass)))
    return await gateway.authenticate(get_locale(hreflang), None, None, cookie)


def _login_url(hreflang: str) -> str:
    """Return the login URL for a storefront, using the localized path when known."""
    locale = get_locale(hreflang)
    return locale.base_url + LOGIN_PATH_BY_HREFLANG.get(hreflang, "anmelden/")


def _parse_notify_data_yaml(raw: str) -> dict[str, str]:
    """Parse the YAML string the user typed into the ``notify_data_template`` field.

    Accepts an empty string (-> empty dict). Raises ``ValueError`` on anything that isn't a
    flat mapping of string keys to string values; the config-flow step converts that into
    a user-facing form error.
    """
    stripped = (raw or "").strip()
    if not stripped:
        return {}
    try:
        parsed = yaml.safe_load(stripped)
    except yaml.YAMLError as err:
        raise ValueError(f"Invalid YAML: {err}") from err
    if not isinstance(parsed, dict):
        raise ValueError("notify_data_template must be a mapping of fields.")
    return {str(k): str(v) for k, v in parsed.items()}


def _profile_schema(
    *,
    defaults: dict[str, Any] | None = None,
    require_nickname: bool = True,
    allow_add_another: bool = True,
) -> vol.Schema:
    """Build the voluptuous schema shared by profile-add forms (config + options)."""
    defaults = defaults or {}
    nickname_field = vol.Required if require_nickname else vol.Optional
    schema: dict[Any, Any] = {
        nickname_field(
            CONF_PROFILE_NICKNAME, default=defaults.get(CONF_PROFILE_NICKNAME, "")
        ): str,
        vol.Optional(
            CONF_PROFILE_PERSON, default=defaults.get(CONF_PROFILE_PERSON)
        ): selector.EntitySelector(selector.EntitySelectorConfig(domain="person")),
        vol.Optional(
            CONF_PROFILE_KEYWORDS, default=defaults.get(CONF_PROFILE_KEYWORDS, "")
        ): str,
        vol.Optional(
            CONF_PROFILE_CATEGORIES, default=defaults.get(CONF_PROFILE_CATEGORIES, "")
        ): str,
        vol.Optional(
            CONF_PROFILE_INCLUDE_NEW, default=defaults.get(CONF_PROFILE_INCLUDE_NEW, True)
        ): bool,
        vol.Optional(
            CONF_PROFILE_INCLUDE_DEALS, default=defaults.get(CONF_PROFILE_INCLUDE_DEALS, True)
        ): bool,
        vol.Optional(
            CONF_PROFILE_DEAL_SCOPE,
            default=defaults.get(CONF_PROFILE_DEAL_SCOPE, DEAL_SCOPE_CURRENT),
        ): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=_deal_scope_options(),
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        ),
        vol.Optional(
            CONF_PROFILE_NOTIFY_SERVICE,
            default=defaults.get(CONF_PROFILE_NOTIFY_SERVICE, ""),
        ): str,
        vol.Optional(
            CONF_PROFILE_NOTIFY_DATA,
            default=defaults.get(CONF_PROFILE_NOTIFY_DATA, ""),
        ): selector.TextSelector(
            selector.TextSelectorConfig(multiline=True)
        ),
    }
    if allow_add_another:
        schema[vol.Optional("add_another", default=False)] = bool
    return vol.Schema(schema)


def _commit_profile(
    user_input: dict[str, Any],
    bucket: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, str] | None]:
    """Normalize a submitted profile form and append it to ``bucket``.

    Returns the updated list and, if validation failed, a dict of ``field -> error_key``.
    An entry replaces a prior one with the same nickname (case-insensitive) so re-submitting
    behaves like an edit.
    """
    nickname = str(user_input.get(CONF_PROFILE_NICKNAME) or "").strip()
    person = user_input.get(CONF_PROFILE_PERSON) or None
    if not (nickname or person):
        return bucket, {"base": "profile_needs_identity"}

    try:
        notify_data = _parse_notify_data_yaml(user_input.get(CONF_PROFILE_NOTIFY_DATA, ""))
    except ValueError:
        return bucket, {CONF_PROFILE_NOTIFY_DATA: "invalid_yaml"}

    normalized = {
        CONF_PROFILE_ID: user_input.get(CONF_PROFILE_ID) or nickname.lower().replace(" ", "_") or uuid.uuid4().hex[:8],
        CONF_PROFILE_NICKNAME: nickname,
        CONF_PROFILE_PERSON: person,
        CONF_PROFILE_KEYWORDS: [
            kw.strip()
            for kw in str(user_input.get(CONF_PROFILE_KEYWORDS, "")).split(",")
            if kw.strip()
        ],
        CONF_PROFILE_CATEGORIES: [
            cat.strip()
            for cat in (user_input.get(CONF_PROFILE_CATEGORIES) or [] if isinstance(user_input.get(CONF_PROFILE_CATEGORIES), list) else str(user_input.get(CONF_PROFILE_CATEGORIES, "")).split(","))
            if cat.strip()
        ],
        CONF_PROFILE_INCLUDE_NEW: bool(user_input.get(CONF_PROFILE_INCLUDE_NEW, True)),
        CONF_PROFILE_INCLUDE_DEALS: bool(user_input.get(CONF_PROFILE_INCLUDE_DEALS, True)),
        CONF_PROFILE_DEAL_SCOPE: user_input.get(CONF_PROFILE_DEAL_SCOPE, DEAL_SCOPE_CURRENT),
        CONF_PROFILE_NOTIFY_SERVICE: str(
            user_input.get(CONF_PROFILE_NOTIFY_SERVICE, "")
        ).strip(),
        CONF_PROFILE_NOTIFY_DATA: notify_data,
        "notification_actions": user_input.get("notification_actions", []),
        "auto_notify": bool(user_input.get("auto_notify", False)),
    }
    remaining = [p for p in bucket if p.get(CONF_PROFILE_ID) != normalized[CONF_PROFILE_ID]]
    remaining.append(normalized)
    return remaining, None


class ProductAlertFlow:
    """Shared conditional wizard for initial setup and options."""

    async def async_step_add_profile(self, user_input=None):
        """Select the recipient before displaying recipient-specific inputs."""
        if user_input is not None:
            self._profile_draft[CONF_PROFILE_PERSON] = user_input.get(CONF_PROFILE_PERSON)
            self._profile_draft["notification_actions"] = user_input.get("notification_actions", [])
            if self._profile_draft[CONF_PROFILE_PERSON]:
                self._profile_draft[CONF_PROFILE_NICKNAME] = ""
                # self._profile_draft["notification_actions"] = []  # Former automatic-only routing.
                self._profile_draft[CONF_PROFILE_NOTIFY_SERVICE] = ""
                self._profile_draft[CONF_PROFILE_NOTIFY_DATA] = ""
                return await self.async_step_profile_watch()
            return await self.async_step_profile_external()
        current = self._profile_draft.get(CONF_PROFILE_PERSON)
        key = (vol.Optional(CONF_PROFILE_PERSON, default=current) if current
               else vol.Optional(CONF_PROFILE_PERSON))
        return self.async_show_form(step_id="add_profile", data_schema=vol.Schema({
            key: selector.EntitySelector(selector.EntitySelectorConfig(domain="person")),
            vol.Optional("notification_actions", default=self._profile_draft.get(
                "notification_actions", []
            )): selector.ActionSelector(),
        }))

    async def async_step_profile_external(self, user_input=None):
        """Configure an external recipient using Home Assistant's native action editor."""
        draft = self._profile_draft
        if user_input is not None:
            if not user_input.get("notification_actions"):
                return self.async_show_form(step_id="profile_external",
                    data_schema=self._external_schema(user_input),
                    errors={"notification_actions": "action_required"})
            if not user_input.get(CONF_PROFILE_NICKNAME, "").strip():
                return self.async_show_form(
                    step_id="profile_external", data_schema=self._external_schema(user_input),
                    errors={CONF_PROFILE_NICKNAME: "profile_needs_identity"},
                )
            draft.update(user_input)
            draft[CONF_PROFILE_NOTIFY_SERVICE] = ""
            draft[CONF_PROFILE_NOTIFY_DATA] = ""
            return await self.async_step_profile_watch()
        return self.async_show_form(step_id="profile_external", data_schema=self._external_schema(draft))

    def _external_schema(self, draft):
        actions = draft.get("notification_actions", [])
        if not actions and draft.get(CONF_PROFILE_NOTIFY_SERVICE):
            data = draft.get(CONF_PROFILE_NOTIFY_DATA, {})
            if isinstance(data, str):
                data = _parse_notify_data_yaml(data)
            actions = [{"action": draft[CONF_PROFILE_NOTIFY_SERVICE], "data": data or {}}]
        return vol.Schema({
            vol.Required(CONF_PROFILE_NICKNAME, default=draft.get(CONF_PROFILE_NICKNAME, "")): str,
            vol.Required("notification_actions", default=actions): selector.ActionSelector(),
        })

    async def _category_options(self):
        """Load stable market-specific top-level categories, not seasonal moments."""
        if getattr(self, "_category_cache", None) is None:
            from homeassistant.helpers.aiohttp_client import async_get_clientsession

            from .infrastructure.http_client import ActionHttpClient, ActionHttpError
            from .infrastructure.sitemap_discovery import SitemapDiscovery

            locale = get_locale(self._profile_locale())
            try:
                result = await SitemapDiscovery(ActionHttpClient(
                    async_get_clientsession(self.hass)
                )).get_endpoints(locale)
                self._category_cache = {item.slug: item.name for item in result.categories}
            except ActionHttpError:
                _LOGGER.warning("Could not load Action categories for %s", locale.hreflang)
                self._category_cache = {}
        return self._category_cache

    async def async_step_profile_watch(self, user_input=None):
        """Group product watches and use a conditional week-selection step."""
        draft = self._profile_draft
        if user_input is not None:
            draft.update(user_input)
            watches = user_input["product_watch"]
            draft[CONF_PROFILE_INCLUDE_NEW] = "new" in watches
            draft[CONF_PROFILE_INCLUDE_DEALS] = "deals" in watches
            if draft[CONF_PROFILE_INCLUDE_DEALS]:
                return await self.async_step_profile_weeks()
            return await self._finish_profile()
        options = dict(await self._category_options())
        current = draft.get(CONF_PROFILE_CATEGORIES, [])
        if isinstance(current, str):
            current = [x.strip() for x in current.split(",") if x.strip()]
        options.update({x: options.get(x, x) for x in current})
        watches = [key for key, field in (
            ("new", CONF_PROFILE_INCLUDE_NEW), ("deals", CONF_PROFILE_INCLUDE_DEALS)
        ) if draft.get(field, True)]
        schema = vol.Schema({
            vol.Optional(CONF_PROFILE_KEYWORDS, default=draft.get(CONF_PROFILE_KEYWORDS, "")): str,
            vol.Optional(CONF_PROFILE_CATEGORIES, default=current): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[{"value": key, "label": label} for key, label in sorted(options.items(), key=lambda x: x[1].casefold())],
                    multiple=True, mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required("product_watch", default=watches): selector.SelectSelector(
                selector.SelectSelectorConfig(options=["new", "deals"], multiple=True,
                    mode=selector.SelectSelectorMode.LIST, translation_key="product_watch")
            ),
            vol.Optional("auto_notify", default=draft.get("auto_notify", True)): bool,
        })
        return self.async_show_form(step_id="profile_watch", data_schema=schema)

    async def async_step_profile_weeks(self, user_input=None):
        draft = self._profile_draft
        if user_input is not None:
            weeks = set(user_input["deal_weeks"])
            if not weeks:
                return self.async_show_form(step_id="profile_weeks", data_schema=self._week_schema([]),
                                            errors={"deal_weeks": "week_required"})
            draft[CONF_PROFILE_DEAL_SCOPE] = (
                DEAL_SCOPE_CURRENT_AND_NEXT if weeks == {"current_week", "next_week"}
                else next(iter(weeks))
            )
            return await self._finish_profile()
        scope = draft.get(CONF_PROFILE_DEAL_SCOPE, DEAL_SCOPE_CURRENT_AND_NEXT)
        weeks = ["current_week", "next_week"] if scope == DEAL_SCOPE_CURRENT_AND_NEXT else [scope]
        return self.async_show_form(step_id="profile_weeks", data_schema=self._week_schema(weeks))

    @staticmethod
    def _week_schema(weeks):
        return vol.Schema({
            vol.Required("deal_weeks", default=weeks): selector.SelectSelector(
                selector.SelectSelectorConfig(options=["current_week", "next_week"], multiple=True,
                    mode=selector.SelectSelectorMode.LIST, translation_key="deal_weeks")
            )
        })

    async def _finish_profile(self):
        draft = self._profile_draft
        if not draft.get(CONF_PROFILE_ID):
            draft[CONF_PROFILE_ID] = uuid.uuid4().hex
        self._profiles, errors = _commit_profile(draft, self._profiles)
        if errors:
            return await self.async_step_add_profile()
        self._profile_draft = {}
        return await self._profile_saved()


class ActionOAuthFlowError(Exception):
    """Return a translatable provider verification failure."""


class ActionDiscounterConfigFlow(ProductAlertFlow, config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the guided setup flow for Action Discounter."""

    VERSION = 2

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._profiles: list[dict[str, Any]] = []
        self._profile_draft: dict[str, Any] = {}
        self._browser_helper_attempt = None
        self._website_session = None
        self._password_task = None
        self._password_result = None
        self._browser_login = None
        self._browser_url = None
        self._website_task = None
        # v2 capture via Dynamic Browser Helper - populated by async_step_browser_capture.
        self._capture_task = None
        self._capture_request_id = None
        self._capture_bookmarklet = None
        self._capture_principal = None
        self._browser_helper_issued = False
        self._oauth_callback = None

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> ActionDiscounterOptionsFlow:
        return ActionDiscounterOptionsFlow(config_entry)

    # ------------------------------ Step 1: storefront ------------------------------
    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Pick the regional storefront (auto-detected via zone.home / HA core)."""
        if user_input is not None:
            hreflang = user_input[CONF_HREFLANG]
            locale = get_locale(hreflang)
            await self.async_set_unique_id(f"{DOMAIN}_{locale.hreflang}")
            self._abort_if_unique_id_configured()
            self._data = {
                CONF_HREFLANG: locale.hreflang,
                CONF_COUNTRY_CODE: locale.country_code,
                CONF_USERNAME: "",
                CONF_SESSION_COOKIE: "",
                CONF_USER_PROFILES: [],
                "setup_product_alerts": user_input.get("setup_product_alerts", False),
            }
            return await self.async_step_account()

        suggested_hreflang = self._suggested_hreflang()
        schema = vol.Schema(
            {
                vol.Required(CONF_HREFLANG, default=suggested_hreflang): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=_locale_options(),
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional("setup_product_alerts", default=False): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    # ------------------------------ Step 2: account branch ------------------------------
    async def async_step_account(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Offer the preferred sign-in method and the available alternatives."""
        menu_options = await self._async_account_methods()
        return await self._async_show_account_menu("account", [*menu_options, "settings"])

    async def _async_account_methods(self):
        # The direct-POST path is universally available (Core, Container, Supervisor,
        # Companion App) and typically completes in < 3 s. Keep it at the top so users
        # see the simplest path first, even if their install previously defaulted to
        # the worker-based ``website_password`` route.
        menu_options = ["direct_password"]
        # The DBH v2 browser-capture path only appears when DBH v2 is installed and a
        # profile is bound to this integration - otherwise there is no benefit over
        # the direct POST.
        if self._browser_capture_available():
            menu_options.append("browser_capture")
        menu_options.extend(["website_password", "login"])
        if "hassio" in self.hass.config.components:
            menu_options.append("browser")
        oauth_available = _OAUTH_SETUP_ENABLED or self._browser_helper_context() is not None
        if oauth_available and await self._async_oauth_implementations():
            menu_options.append("oauth")
        return menu_options

    def _browser_capture_available(self):
        """Report whether the loaded DBH helper exposes the v2 ``start_capture`` API."""
        try:
            from custom_components.dynamic_browser_helper import runtime
            from custom_components.dynamic_browser_helper.domain import models
        except ImportError:
            return False
        try:
            runtime.get_api(self.hass, version=2)
        except models.InteractionError:
            return False
        return True

    async def async_step_reconfigure(self, user_input=None):
        """Offer account renewal for an existing integration entry."""
        self._data = dict(self._get_reconfigure_entry().data)
        return await self._async_show_account_menu(
            "reconfigure", await self._async_account_methods()
        )

    async def _async_config_translations(self):
        from homeassistant.helpers.translation import async_get_translations

        return await async_get_translations(self.hass, self.hass.config.language, "config", {DOMAIN})

    async def _async_show_account_menu(self, step_id, options):
        """Keep the menu readable when the frontend has older translations cached."""
        translations = await self._async_config_translations()
        prefix = f"component.{DOMAIN}.config.step.{step_id}.menu_options"
        fallback = {
            "direct_password": "🔐 Sign in directly with email and password",
            "browser_capture": "🪄 Open Action in my own browser (Dynamic Browser Helper)",
            "website_password": "💻 Sign in via managed browser worker",
            "login": "🍪 Session cookie",
            "browser": "🌐 Chromium",
            "oauth": "🔑 Action (OAuth)",
            "dynamic_browser_helper": "Sign in on action.com (automatic session transfer)",
            "settings": "➡️ Continue without an account",
        }
        return self.async_show_menu(
            step_id=step_id,
            menu_options={key: translations.get(f"{prefix}.{key}") or fallback[key] for key in options},
        )

    async def _async_account_error(self, key):
        """Send a readable error even when the frontend has no translation for it."""
        translations = await self._async_config_translations()
        return translations.get(f"component.{DOMAIN}.config.error.{key}") or _ACCOUNT_ERROR_FALLBACK[key]

    async def async_step_login(self, user_input=None):
        """Connect a session the user obtained by signing in on the Action website."""
        hreflang = self._data[CONF_HREFLANG]
        errors = {}
        if user_input is not None:
            cookie = str(user_input[CONF_SESSION_COOKIE]).strip()
            if cookie and await _validate_cookie(self.hass, hreflang, cookie):
                return await self._async_save_account({CONF_SESSION_COOKIE: cookie})
            errors["base"] = await self._async_account_error("invalid_session")

        return self.async_show_form(
            step_id="login",
            data_schema=vol.Schema({
                vol.Required(CONF_SESSION_COOKIE): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
            }),
            errors=errors,
            description_placeholders={
                "login_url": _login_url(hreflang),
                "login_helper_url": LOGIN_HELPER_URL,
            },
        )

    async def _password_backend(self):
        from .infrastructure.native_chromium import chromium_path

        if "hassio" in self.hass.config.components:
            from aiohasupervisor import SupervisorError
            from homeassistant.components.hassio.handler import get_supervisor_client
            from homeassistant.components.http import KEY_HASS_USER, current_request

            try:
                async with asyncio.timeout(6):
                    addons = await get_supervisor_client(self.hass).addons.list()
                for addon in addons:
                    if (addon.slug.endswith("_login_browser") and addon.url == WORKER_REPO
                            and addon.state == "started"):
                        request = current_request.get()
                        user = request.get(KEY_HASS_USER) if request is not None else None
                        if user and user.is_active and user.is_admin:
                            return ("worker", user.id, f"/hassio/ingress/{addon.slug}")
            except (SupervisorError, TimeoutError):
                pass
        path = await self.hass.async_add_executor_job(chromium_path)
        return ("local", path, None) if path else None

    async def async_step_website_password(self, user_input=None):
        """Use the localized Action website form for setup and reconfiguration."""
        if self._password_task is not None:
            return self._password_progress()
        backend = await self._password_backend()
        if backend is None:
            step = "website_worker" if "hassio" in self.hass.config.components else "website_runtime"
            return self.async_show_form(step_id=step, data_schema=vol.Schema({}),
                                       description_placeholders={"repository": WORKER_INSTALL})
        if user_input is not None:
            self._password_task = self.hass.async_create_background_task(
                self._website_sign_in(backend, user_input[CONF_USERNAME].strip(), user_input[CONF_PASSWORD]),
                "Action website sign-in",
            )
            return self._password_progress()
        return self.async_show_form(step_id="website_password", data_schema=vol.Schema({
            vol.Required(CONF_USERNAME): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)),
            vol.Required(CONF_PASSWORD): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
        }))

    async def async_step_direct_password(self, user_input=None):
        """🔐 Plan A - send credentials straight to Action's /api/auth/login route.

        No Companion-App worker, no Chromium, no DBH; this path works on every Home
        Assistant install and completes in under 3 s when the credentials are valid.
        When Action's heuristics raise an invisible-reCAPTCHA challenge (HTTP 403 or
        ``LOGIN_ERROR_RECAPTCHA``), the step automatically pivots to the Browser Helper
        capture path (when DBH v2 is installed) so the user never hits a dead end.
        """
        from homeassistant.helpers.aiohttp_client import async_get_clientsession

        from .infrastructure.direct_login import (
            ERR_INVALID_CREDENTIALS,
            ERR_PENDING_VERIFICATION,
            ERR_RATE_LIMITED,
            ERR_RECAPTCHA_REQUIRED,
            ERR_TRANSPORT,
            ERR_UNEXPECTED,
            DirectLoginClient,
            DirectLoginError,
        )

        errors: dict[str, str] = {}
        hreflang = self._data[CONF_HREFLANG]

        if user_input is not None:
            email = str(user_input[CONF_USERNAME]).strip()
            password = user_input[CONF_PASSWORD]
            client = DirectLoginClient(async_get_clientsession(self.hass))
            try:
                result = await client.login(email, password, hreflang)
            except DirectLoginError as err:
                del password
                if err.code == ERR_RECAPTCHA_REQUIRED and self._browser_capture_available():
                    # Hand the operator off to the DBH-based capture; the recaptcha
                    # is a transient, IP-scoped heuristic they can usually bypass by
                    # signing in in their own browser session.
                    return await self.async_step_browser_capture()
                errors["base"] = {
                    ERR_INVALID_CREDENTIALS: "direct_invalid_credentials",
                    ERR_PENDING_VERIFICATION: "direct_pending_verification",
                    ERR_RATE_LIMITED: "direct_rate_limited",
                    ERR_RECAPTCHA_REQUIRED: "direct_recaptcha",
                    ERR_TRANSPORT: "direct_transport",
                    ERR_UNEXPECTED: "direct_unexpected",
                }.get(err.code, "direct_unexpected")
            else:
                del password
                return await self._async_save_account({
                    CONF_SESSION_COOKIE: result.cookie_header,
                    CONF_USERNAME: result.account_label,
                })

        return self.async_show_form(
            step_id="direct_password",
            data_schema=vol.Schema({
                vol.Required(CONF_USERNAME): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.EMAIL)),
                vol.Required(CONF_PASSWORD): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
            }),
            errors=errors,
            description_placeholders={
                "signin_url": _login_url(hreflang),
                "browser_capture_available": (
                    "1" if self._browser_capture_available() else "0"
                ),
            },
        )

    async def async_step_browser_capture(self, user_input=None):
        """🪄 Plan B - cookie capture via Dynamic Browser Helper v2.

        The user signs in using their own browser; a per-request bookmarklet returns
        the ``Cookie`` header to a same-origin HA endpoint; the capture flow completes
        without ever asking the user for their password.
        """
        from homeassistant.helpers.aiohttp_client import async_get_clientsession

        from .infrastructure.auth_gateway import ActionWebAuthGateway
        from .infrastructure.browser_capture import (
            BrowserCaptureFailed,
            BrowserCaptureUnavailable,
            start_capture,
            wait_for_capture,
        )
        from .infrastructure.http_client import ActionHttpClient

        hreflang = self._data[CONF_HREFLANG]

        # First entry builds the capture job; subsequent ones poll the background task.
        if getattr(self, "_capture_task", None) is None:
            try:
                from custom_components.dynamic_browser_helper.domain import models
            except ImportError:
                return self.async_show_form(
                    step_id="browser_capture_unavailable", data_schema=vol.Schema({}),
                )
            user = self.hass.auth.async_get_user_by_id(
                self.context.get("user_id") or ""
            )
            if user is None:
                for candidate in self.hass.auth.async_get_users():
                    if candidate.is_admin and candidate.is_active:
                        user = candidate
                        break
            if user is None:
                return self.async_show_form(
                    step_id="browser_capture_unavailable", data_schema=vol.Schema({}),
                )
            principal = models.Principal(user.id, user.is_admin)
            try:
                request_id, bookmarklet = await start_capture(
                    self.hass, principal=principal, hreflang=hreflang,
                )
            except BrowserCaptureUnavailable:
                return self.async_show_form(
                    step_id="browser_capture_unavailable", data_schema=vol.Schema({}),
                )
            self._capture_request_id = request_id
            self._capture_bookmarklet = bookmarklet
            self._capture_principal = principal
            self._capture_task = self.hass.async_create_background_task(
                wait_for_capture(
                    self.hass,
                    request_id=request_id,
                    principal=principal,
                    timeout=600,
                ),
                "Action browser capture",
            )

        if self._capture_task.done():
            try:
                result = self._capture_task.result()
            except BrowserCaptureFailed:
                self._capture_task = None
                return self.async_show_form(
                    step_id="browser_capture",
                    data_schema=vol.Schema({}),
                    errors={"base": "browser_capture_failed"},
                    description_placeholders={
                        "signin_url": _login_url(hreflang),
                        "bookmarklet": self._capture_bookmarklet,
                    },
                )
            # Verify the cookie resolves to an authenticated hub before saving.
            http_session = async_get_clientsession(self.hass)
            gateway = ActionWebAuthGateway(ActionHttpClient(http_session))
            ok = await gateway.authenticate(
                get_locale(hreflang), None, None, result.cookie_header,
            )
            self._capture_task = None
            if not ok:
                return self.async_show_form(
                    step_id="browser_capture",
                    data_schema=vol.Schema({}),
                    errors={"base": "invalid_session"},
                    description_placeholders={
                        "signin_url": _login_url(hreflang),
                        "bookmarklet": self._capture_bookmarklet,
                    },
                )
            return await self._async_save_account({
                CONF_SESSION_COOKIE: result.cookie_header,
            })

        return self.async_show_progress(
            step_id="browser_capture",
            progress_action="browser_capture_waiting",
            progress_task=self._capture_task,
            description_placeholders={
                "signin_url": _login_url(hreflang),
                "bookmarklet": self._capture_bookmarklet,
            },
        )

    async def async_step_browser_capture_unavailable(self, user_input=None):
        """Terminal step shown when DBH v2 is missing and Plan B can't proceed."""
        return self.async_abort(reason="browser_capture_unavailable")

    async def async_step_website_worker(self, user_input=None):
        return await self.async_step_website_password()

    async def async_step_website_runtime(self, user_input=None):
        return await self.async_step_website_password()

    def _password_progress(self):
        if self._password_task.done():
            next_step, self._password_result = self._password_task.result()
            self._password_task = None
            return self.async_show_progress_done(next_step_id=next_step)
        return self.async_show_progress(step_id="website_password", progress_action="website_password",
                                        progress_task=self._password_task)

    async def _website_sign_in(self, backend, email, password):
        from homeassistant.helpers.aiohttp_client import async_get_clientsession

        from .infrastructure.sitemap_discovery import discover_login_url

        mode, destination, self._browser_url = backend
        locale = get_locale(self._data[CONF_HREFLANG])
        keep_window = False
        browser = None
        try:
            url = await discover_login_url(async_get_clientsession(self.hass), locale, _login_url(locale.hreflang))
            browser = (await BrowserLogin.worker(destination, url) if mode == "worker"
                       else await BrowserLogin.local(destination, url))
            self._browser_login = browser
            submitted = await browser.submit_password(url, email, password)
            del password, email
            if submitted:
                previous = None
                for _ in range(12):
                    await asyncio.sleep(1)
                    cookie = await browser.receipt_cookies()
                    if cookie and cookie != previous:
                        if await _validate_cookie(self.hass, locale.hreflang, cookie):
                            return "website_verified", cookie
                        previous = cookie
            if self._browser_url and not browser.closed:
                keep_window = True
                return "website_interactive", None
            return "website_retry", None
        except (BrowserLoginError, ClientError, OSError, EOFError, TimeoutError, ValueError, TypeError, KeyError):
            return "website_problem", None
        finally:
            if browser and not keep_window:
                await browser.close()

    async def async_step_website_verified(self, user_input=None):
        cookie, self._password_result = self._password_result, None
        if not cookie:
            return await self.async_step_website_password()
        return await self._async_save_account({CONF_SESSION_COOKIE: cookie})

    async def async_step_website_problem(self, user_input=None):
        if user_input is not None:
            return await self.async_step_website_password()
        return self.async_show_form(step_id="website_problem", data_schema=vol.Schema({}))

    async def async_step_website_retry(self, user_input=None):
        if user_input is not None:
            return await self.async_step_website_password()
        return self.async_show_form(step_id="website_retry", data_schema=vol.Schema({}))

    async def async_step_website_interactive(self, user_input=None):
        browser = self._browser_login
        if browser is None or browser.closed:
            return await self.async_step_website_problem()
        errors = {}
        if user_input is not None:
            try:
                cookie = await browser.receipt_cookies()
                if cookie and await _validate_cookie(self.hass, self._data[CONF_HREFLANG], cookie):
                    await browser.close()
                    return await self._async_save_account({CONF_SESSION_COOKIE: cookie})
            except (BrowserLoginError, ClientError, OSError, TypeError, TimeoutError):
                await browser.close()
                return await self.async_step_website_problem()
            errors["base"] = "browser_session_invalid"
        return self.async_show_form(step_id="website_interactive", data_schema=vol.Schema({}),
                                    description_placeholders={"browser_url": self._browser_url}, errors=errors)

    async def async_step_dynamic_browser_helper(self, user_input=None):
        """Continue the OAuth sign-in in this device's browser or Companion App."""
        context = self._browser_helper_context()
        if context is None:
            return self._oauth_problem("browser_helper_unavailable", return_to_menu=True)
        return await self._async_start_oauth(
            "dynamic_browser_helper", user_input, browser_helper=context
        )

    async def async_step_website_session_complete(self, user_input=None):
        """Persist the validated session once the progress step has completed."""
        task = self._website_task
        self._website_task = None
        self._website_session = None
        cookie = task.result()
        if cookie is None:
            return self._oauth_problem("website_session_expired", return_to_menu=True)
        return await self._async_save_account({CONF_SESSION_COOKIE: cookie})

    @callback
    def async_remove(self):
        """Revoke any outstanding browser pairing when the flow is closed."""
        if self._password_task is not None and not self._password_task.done():
            self._password_task.cancel()
        if self._browser_login is not None and not self._browser_login.closed:
            self.hass.async_create_task(self._browser_login.close())
        self._password_result = None
        if self._website_session is not None:
            self._website_session.close()
        if self._website_task is not None and not self._website_task.done():
            self._website_task.cancel()

    async def _async_chromium_addon(self):
        """Return the official Mincka Chromium app found by Supervisor."""
        from aiohasupervisor import SupervisorError
        from homeassistant.components.hassio.handler import get_supervisor_client

        client = get_supervisor_client(self.hass)
        try:
            async with asyncio.timeout(8):
                for candidate in await client.addons.list():
                    if candidate.slug.endswith("_chromium") and candidate.url == ADDON_URL:
                        return await client.addons.addon_info(candidate.slug)
        except (SupervisorError, TimeoutError) as err:
            raise BrowserLoginError from err
        return None

    async def async_step_browser(self, user_input=None):
        """Open an isolated browser window for the official Action login."""
        from homeassistant.helpers.aiohttp_client import async_get_clientsession

        error = "browser_unavailable"
        try:
            addon = await self._async_chromium_addon()
            if addon is None or addon.state != "started":
                error = "browser_addon_missing"
            elif configuration_error := _chromium_configuration_error(addon):
                error = configuration_error
            else:
                port = int(addon.options.get("CHROMIUM_REMOTE_DEBUGGING_PORT", "9222"))
                if not 1 <= port <= 65535:
                    raise ValueError
                state = self.hass.data.setdefault(f"{DOMAIN}_browser_login", {})
                lock = state.setdefault("lock", asyncio.Lock())
                async with lock:
                    active = state.get("active")
                    if active is not None and not active.closed:
                        error = "browser_busy"
                    else:
                        self._browser_login = await BrowserLogin.open(
                            async_get_clientsession(self.hass),
                            f"http://{addon.ip_address}:{port}",
                            _login_url(self._data[CONF_HREFLANG]),
                        )
                        state["active"] = self._browser_login
                        self._browser_url = f"/hassio/ingress/{addon.slug}"
                        return await self.async_step_browser_finish()
        except (BrowserLoginError, TypeError, ValueError):
            pass
        return self.async_show_form(
            step_id="browser",
            data_schema=vol.Schema({}),
            errors={"base": await self._async_account_error(error)},
            description_placeholders={"addon_repository": ADDON_REPOSITORY_URL},
        )

    async def async_step_browser_finish(self, user_input=None):
        """Verify and save only the session from the interactive browser window."""
        errors = {}
        if user_input is not None:
            browser = self._browser_login
            if browser.closed:
                return await self.async_step_browser()
            try:
                cookie = await browser.receipt_cookies()
            except BrowserLoginError:
                await browser.close()
                return await self.async_step_browser()

            if cookie and await _validate_cookie(self.hass, self._data[CONF_HREFLANG], cookie):
                await browser.close()
                return await self._async_save_account({CONF_SESSION_COOKIE: cookie})
            errors["base"] = await self._async_account_error("browser_session_invalid")
        return self.async_show_form(
            step_id="browser_finish",
            data_schema=vol.Schema({}),
            errors=errors,
            description_placeholders={"browser_url": self._browser_url},
        )

    async def _async_oauth_implementations(self):
        from homeassistant.helpers.config_entry_oauth2_flow import async_get_implementations

        from .application_credentials import ActionOAuthImplementation

        return {
            key: implementation
            for key, implementation in (await async_get_implementations(self.hass, DOMAIN)).items()
            if isinstance(implementation, ActionOAuthImplementation)
        }

    def _browser_helper_context(self):
        if "dynamic_browser_helper" not in self.hass.config.components:
            return None
        from .browser_helper import get_browser_helper

        return get_browser_helper(self.hass)

    async def async_step_oauth(self, user_input=None):
        """Start the separate provider OAuth path when available."""
        context = self._browser_helper_context()
        if context is not None:
            # Core's signed state identifies the flow. A new attempt needs a new flow ID.
            if self._browser_helper_issued:
                return self._oauth_problem("browser_helper_incomplete", return_to_menu=True)
            return await self._async_start_oauth("oauth", user_input, browser_helper=context)
        if not _OAUTH_SETUP_ENABLED:
            return self._oauth_problem("browser_helper_unavailable", return_to_menu=True)
        return await self._async_start_oauth("oauth", user_input)

    async def _async_start_oauth(self, step_id, user_input, *, browser_helper=None):
        implementations = await self._async_oauth_implementations()
        if not implementations:
            return self._oauth_problem(
                "oauth_missing_credentials", return_to_menu=browser_helper is not None
            )

        preferred = self._data.get("auth_implementation")
        if user_input is None and preferred in implementations:
            user_input = {"implementation": preferred}
        if user_input is None and len(implementations) > 1:
            return self.async_show_form(
                step_id=step_id,
                data_schema=vol.Schema({
                    vol.Required("implementation"): vol.In(
                        {key: impl.name for key, impl in implementations.items()}
                    ),
                }),
            )

        key = user_input["implementation"] if user_input else next(iter(implementations))
        self._oauth_implementation = implementations.get(key)
        if self._oauth_implementation is None:
            return self._oauth_problem(
                "oauth_missing_credentials", return_to_menu=browser_helper is not None
            )
        try:
            url = await self._oauth_implementation.async_generate_authorize_url(self.flow_id)
        except RuntimeError:
            return self._oauth_problem("oauth_failed")

        self._oauth_callback = None
        if browser_helper is None:
            self._browser_helper_attempt = None
            return self.async_external_step(step_id="oauth_callback", url=url)

        from .browser_helper import BrowserHelperAttempt, BrowserHelperUnavailable

        entry = (
            self._get_reconfigure_entry()
            if self.source == config_entries.SOURCE_RECONFIGURE
            else None
        )
        try:
            self._browser_helper_attempt = BrowserHelperAttempt(
                *browser_helper, self.flow_id, url, entry=entry
            )
        except BrowserHelperUnavailable:
            return self._oauth_problem("browser_helper_unavailable", return_to_menu=True)
        self._browser_helper_issued = True
        return self.async_external_step(
            step_id="dynamic_browser_callback", url=self._browser_helper_attempt.provider_url
        )

    async def async_step_dynamic_browser_callback(self, user_input=None):
        """Wait for the provider callback and ignore arbitrary config-flow submissions."""
        attempt = self._browser_helper_attempt
        if attempt.is_waiting():
            if not attempt.accepts_callback(user_input):
                return self.async_external_step(
                    step_id="dynamic_browser_callback", url=attempt.panel_url
                )
            self._oauth_callback = user_input
        return self.async_external_step_done(next_step_id="oauth_complete")

    async def async_step_oauth_callback(self, user_input):
        """Resume the direct flow after Home Assistant verifies the callback state."""
        self._oauth_callback = user_input
        return self.async_external_step_done(next_step_id="oauth_complete")

    async def async_step_oauth_complete(self, user_input=None):
        """Finish account authorization and save only a verified grant."""
        attempt = self._browser_helper_attempt
        self._browser_helper_attempt = None
        external_data = self._oauth_callback
        self._oauth_callback = None
        if not external_data or not external_data.get("code"):
            if attempt is not None:
                attempt.cancel()
                if not external_data:
                    return self._oauth_problem("browser_helper_incomplete")
            return self._oauth_problem("oauth_failed")

        if attempt is None:
            try:
                account = await self._async_exchange_oauth(external_data)
            except ActionOAuthFlowError as err:
                return self._oauth_problem(str(err))
        else:
            account = None
            problem = None
            reference = uuid.uuid4().hex

            async def verify():
                nonlocal account, problem
                try:
                    account = await self._async_exchange_oauth(external_data)
                except ActionOAuthFlowError as err:
                    problem = str(err)
                    raise
                return account["oauth_token"]["account_fingerprint"]

            error = await attempt.verify(verify, reference)
            if error or account is None:
                return self._oauth_problem(problem or error or "browser_helper_incomplete")

        return await self._async_save_account(account)

    async def _async_exchange_oauth(self, external_data):
        """Exchange a code and require both stable identity and Action receipt access."""
        from homeassistant.helpers.aiohttp_client import async_get_clientsession

        from .infrastructure.auth_gateway import ActionWebAuthGateway
        from .infrastructure.http_client import ActionHttpClient
        from .infrastructure.oauth_device import OAuthError, parse_token

        implementation = self._oauth_implementation
        try:
            response = await implementation.async_resolve_external_data(external_data)
            token = parse_token(response, previous={
                "auth_implementation": implementation.domain,
                "client_id": implementation.client_id,
                "grant_id": uuid.uuid4().hex,
            })
            subject = await implementation.client.account_subject(token["access_token"])
        except (OAuthError, KeyError, TypeError):
            raise ActionOAuthFlowError("oauth_failed") from None

        gateway = ActionWebAuthGateway(ActionHttpClient(async_get_clientsession(self.hass)))
        if not await gateway.authenticate_bearer(
            get_locale(self._data[CONF_HREFLANG]), token["access_token"]
        ):
            raise ActionOAuthFlowError("oauth_receipts_failed")

        token["account_fingerprint"] = sha256(subject.encode()).hexdigest()
        return {
            "oauth_token": token,
            "auth_implementation": implementation.domain,
            CONF_SESSION_COOKIE: "",
        }

    async def _async_save_account(self, account_data):
        """Save the validated account without keeping credentials from the prior method."""
        if self.source == config_entries.SOURCE_RECONFIGURE:
            entry = self._get_reconfigure_entry()
            options = dict(entry.options)
            for key in ("oauth_token", CONF_SESSION_COOKIE, CONF_PASSWORD):
                options.pop(key, None)
            data = dict(entry.data)
            data.pop(CONF_PASSWORD, None)
            data.pop("oauth_token", None)
            data.pop("auth_implementation", None)
            self.hass.config_entries.async_update_entry(
                entry, data={**data, **account_data}, options=options
            )
            return self.async_abort(reason="reconfigure_successful")
        self._data.update(account_data)
        return await self.async_step_settings()

    def _oauth_problem(self, reason, *, return_to_menu=False):
        if self.source == config_entries.SOURCE_RECONFIGURE and not return_to_menu:
            return self.async_abort(reason=reason)
        return self.async_show_form(step_id="oauth_problem", errors={"base": reason})

    async def async_step_oauth_problem(self, user_input=None):
        """Return to the account menu for the current flow."""
        if self.source == config_entries.SOURCE_RECONFIGURE:
            return await self.async_step_reconfigure()
        return await self.async_step_account()

    # ------------------------------ Step 4: general settings ------------------------------
    async def async_step_settings(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Collect store radius / max-stores, then jump into the profile loop."""
        if user_input is not None:
            self._data[CONF_STORE_RADIUS_KM] = float(user_input[CONF_STORE_RADIUS_KM])
            self._data[CONF_MAX_STORES] = int(user_input[CONF_MAX_STORES])
            if self._data.pop("setup_product_alerts", False):
                return await self.async_step_add_profile()
            return self._create_action_entry()

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_STORE_RADIUS_KM, default=DEFAULT_STORE_RADIUS_KM
                ): vol.All(vol.Coerce(float), vol.Range(min=1.0, max=200.0)),
                vol.Required(CONF_MAX_STORES, default=DEFAULT_MAX_STORES): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=20)
                ),
            }
        )
        return self.async_show_form(step_id="settings", data_schema=schema)

    # ------------------------------ Step 5+: profile loop ------------------------------
    def _profile_locale(self):
        return self._data[CONF_HREFLANG]

    async def _profile_saved(self):
        return await self.async_step_profile_more()

    async def async_step_profile_more(self, user_input=None):
        if user_input is not None:
            if user_input.get("add_another"):
                return await self.async_step_add_profile()
            return self._create_action_entry()
        return self.async_show_form(step_id="profile_more", data_schema=vol.Schema({
            vol.Optional("add_another", default=False): bool,
        }))

    def _create_action_entry(self):
        self._data[CONF_USER_PROFILES] = self._profiles
        locale = get_locale(self._data[CONF_HREFLANG])
        return self.async_create_entry(title=f"Action ({locale.hreflang})", data=self._data)

    # ------------------------------ helpers ------------------------------
    def _suggested_hreflang(self) -> str:
        """Resolve a sensible default hrefLang from the HA core context."""
        home_state = self.hass.states.get("zone.home")
        home_lat = (
            home_state.attributes.get("latitude") if home_state else self.hass.config.latitude
        )
        home_lon = (
            home_state.attributes.get("longitude")
            if home_state
            else self.hass.config.longitude
        )
        return resolve_hreflang_from_context(
            home_lat=home_lat,
            home_lon=home_lon,
            core_country=self.hass.config.country,
            core_language=self.hass.config.language,
            time_zone=self.hass.config.time_zone,
        )


class ActionDiscounterOptionsFlow(ProductAlertFlow, config_entries.OptionsFlow):
    """Manage general settings, account re-login, and the 1..n profile list."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry
        self._profile_draft: dict[str, Any] = {}
        self._profiles: list[dict[str, Any]] = list(
            config_entry.options.get(
                CONF_USER_PROFILES,
                config_entry.data.get(CONF_USER_PROFILES, []),
            )
        )

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        menu_options = ["settings", "add_profile", "edit_profile", "remove_profile"]
        if self._entry.options.get(CONF_SESSION_COOKIE, self._entry.data.get(CONF_SESSION_COOKIE)):
            menu_options.insert(1, "login")
        return self.async_show_menu(step_id="init", menu_options=menu_options)

    async def async_step_settings(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        if user_input is not None:
            merged = dict(self._entry.options)
            merged.update(user_input)
            merged[CONF_USER_PROFILES] = self._profiles
            return self.async_create_entry(title="", data=merged)

        current_radius = self._entry.options.get(
            CONF_STORE_RADIUS_KM,
            self._entry.data.get(CONF_STORE_RADIUS_KM, DEFAULT_STORE_RADIUS_KM),
        )
        current_max = self._entry.options.get(
            CONF_MAX_STORES,
            self._entry.data.get(CONF_MAX_STORES, DEFAULT_MAX_STORES),
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_STORE_RADIUS_KM, default=current_radius): vol.All(
                    vol.Coerce(float), vol.Range(min=1.0, max=200.0)
                ),
                vol.Required(CONF_MAX_STORES, default=current_max): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=20)
                ),
            }
        )
        return self.async_show_form(step_id="settings", data_schema=schema)

    async def async_step_login(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Replace or remove the stored session cookie after it has expired."""
        hreflang = self._entry.data.get(CONF_HREFLANG, "de-de")
        errors = {}
        if user_input is not None:
            cookie = str(user_input.get(CONF_SESSION_COOKIE, "")).strip()
            if cookie and not await _validate_cookie(self.hass, hreflang, cookie):
                errors[CONF_SESSION_COOKIE] = "invalid_session"
            else:
                merged = dict(self._entry.options)
                merged[CONF_USER_PROFILES] = self._profiles
                merged[CONF_USERNAME] = str(user_input.get(CONF_USERNAME, "")).strip()
                merged[CONF_SESSION_COOKIE] = cookie
                merged["oauth_token"] = None
                return self.async_create_entry(title="", data=merged)
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_USERNAME,
                    default=self._entry.options.get(
                        CONF_USERNAME, self._entry.data.get(CONF_USERNAME, "")
                    ),
                ): str,
                vol.Optional(CONF_SESSION_COOKIE, default=""): selector.TextSelector(
                    selector.TextSelectorConfig(multiline=True)
                ),
            }
        )
        return self.async_show_form(
            step_id="login",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "login_url": _login_url(hreflang),
                "login_helper_url": LOGIN_HELPER_URL,
            },
        )

    def _profile_locale(self):
        return self._entry.data.get(CONF_HREFLANG, "de-de")

    async def _profile_saved(self):
        merged = dict(self._entry.options)
        merged[CONF_USER_PROFILES] = self._profiles
        return self.async_create_entry(title="", data=merged)

    async def async_step_edit_profile(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Two-stage edit: first pick the profile id, then re-use the add-profile form."""
        if not self._profiles:
            return self.async_abort(reason="no_profiles")
        if user_input is None:
            schema = vol.Schema(
                {
                    vol.Required(CONF_PROFILE_ID): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=self._profile_options())
                    )
                }
            )
            return self.async_show_form(step_id="edit_profile", data_schema=schema)

        selected_id = user_input[CONF_PROFILE_ID]
        current = next(
            (p for p in self._profiles if p.get(CONF_PROFILE_ID) == selected_id), None
        )
        if current is None:
            return self.async_abort(reason="no_profiles")
        self._profile_draft = {
            **current,
            CONF_PROFILE_KEYWORDS: ",".join(current.get(CONF_PROFILE_KEYWORDS, [])),
            CONF_PROFILE_NOTIFY_DATA: yaml.safe_dump(current.get(CONF_PROFILE_NOTIFY_DATA, {})),
        }
        return await self.async_step_add_profile()

    async def async_step_remove_profile(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        if not self._profiles:
            return self.async_abort(reason="no_profiles")
        if user_input is not None:
            target = user_input[CONF_PROFILE_ID]
            self._profiles = [p for p in self._profiles if p.get(CONF_PROFILE_ID) != target]
            merged = dict(self._entry.options)
            merged[CONF_USER_PROFILES] = self._profiles
            return self.async_create_entry(title="", data=merged)

        schema = vol.Schema(
            {
                vol.Required(CONF_PROFILE_ID): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=self._profile_options())
                )
            }
        )
        return self.async_show_form(step_id="remove_profile", data_schema=schema)

    def _profile_options(self) -> list[selector.SelectOptionDict]:
        """Build dropdown options from the stored profile list."""
        return [
            selector.SelectOptionDict(
                value=p[CONF_PROFILE_ID],
                label=p.get(CONF_PROFILE_NICKNAME) or p.get(CONF_PROFILE_PERSON) or p[CONF_PROFILE_ID],
            )
            for p in self._profiles
            if p.get(CONF_PROFILE_ID)
        ]
