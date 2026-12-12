"""ConfigFlow and OptionsFlow for Action.com Non-Food-Discounter.

The UI walks the user through four steps:

1. **Storefront** (``async_step_user``) - pick the regional Action.com storefront, auto-detected
   from ``zone.home`` coordinates / HA core country / time zone.
2. **Account** (``async_step_account``) - branch into a guided login or continue without an
   account (basic features remain fully functional without one).
3. **Login** (``async_step_direct_password`` or ``async_step_login``) - verify an Action.com
   session before connecting one account per config entry.
4. **Settings & profiles** (``async_step_settings`` -> ``async_step_add_profile``) - radius,
   max stores, then an iterative profile loop. Each profile has a nickname, optional
   ``person`` entity, keyword / category watch list and an optional custom notification
   channel (service name + YAML data template supporting ``{{ title }}`` and
   ``{{ message }}`` variables).
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

import voluptuous as vol
import yaml
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .compat import create_store
from .const import (
    CONF_COUNTRY_CODE,
    CONF_ENABLE_SIDEBAR_PANEL,
    CONF_HREFLANG,
    CONF_MAX_STORES,
    CONF_PASSWORD,
    CONF_PROFILE_CATEGORIES,
    CONF_PROFILE_DEAL_SCOPE,
    CONF_PROFILE_ENABLED,
    CONF_PROFILE_SHOW_IN_PANEL,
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
from .infrastructure.locale_registry import (
    LOCALE_REGISTRY,
    get_locale,
    resolve_hreflang_from_context,
)

_LOGGER = logging.getLogger(__name__)

LOGIN_HELPER_URL = (
    "https://seb5594.github.io/hass-action_eu_discounter-integration/login-helper/"
)
_PROFILE_CATEGORY_ROOTS = "_category_roots"
_PROFILE_CATEGORY_ROOTS_INITIAL = "_category_roots_initial"

# Localized paths to ``my Action.com`` are not predictable per market, so we always link users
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
    """Build selectable dropdown options for all 20 Action.com hrefLang storefronts."""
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


_ACCOUNT_ERROR_FALLBACK = {
    "invalid_session": "The Action.com session could not be verified. Sign in again and check receipt access.",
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


def _normalize_profile_values(value: Any) -> list[str]:
    """Normalize current tag lists and legacy comma-separated profile values."""
    values = value if isinstance(value, (list, tuple, set)) else str(value or "").split(",")
    output = []
    seen = set()
    for item in values:
        normalized = str(item).strip()
        key = normalized.casefold()
        if normalized and key not in seen:
            output.append(normalized)
            seen.add(key)
    return output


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
        CONF_PROFILE_KEYWORDS: _normalize_profile_values(
            user_input.get(CONF_PROFILE_KEYWORDS)
        ),
        CONF_PROFILE_CATEGORIES: _normalize_profile_values(
            user_input.get(CONF_PROFILE_CATEGORIES)
        ),
        CONF_PROFILE_INCLUDE_NEW: bool(user_input.get(CONF_PROFILE_INCLUDE_NEW, True)),
        CONF_PROFILE_INCLUDE_DEALS: bool(user_input.get(CONF_PROFILE_INCLUDE_DEALS, True)),
        CONF_PROFILE_DEAL_SCOPE: user_input.get(CONF_PROFILE_DEAL_SCOPE, DEAL_SCOPE_CURRENT),
        CONF_PROFILE_ENABLED: bool(user_input.get(CONF_PROFILE_ENABLED, True)),
        CONF_PROFILE_SHOW_IN_PANEL: bool(user_input.get(CONF_PROFILE_SHOW_IN_PANEL, True)),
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
            # ActionSelector is optional for person profiles.  Preserve an
            # existing custom action when older HA clients omit the optional
            # field from the submitted form; when the field is present (also
            # as an empty list) the user's edit is respected.
            if "notification_actions" in user_input:
                self._profile_draft["notification_actions"] = user_input["notification_actions"] or []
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
        """Load the complete Action.com sitemap category hierarchy."""
        if getattr(self, "_category_cache", None) is None:
            from homeassistant.helpers.aiohttp_client import async_get_clientsession

            from .infrastructure.http_client import ActionHttpClient, ActionHttpError
            from .infrastructure.sitemap_discovery import SitemapDiscovery

            locale = get_locale(self._profile_locale())
            try:
                result = await SitemapDiscovery(ActionHttpClient(
                    async_get_clientsession(self.hass)
                )).get_endpoints(locale)
                self._category_cache = {
                    item.slug: item
                    for item in sorted(
                        result.categories,
                        key=lambda item: tuple(item.slug.casefold().split("/")),
                    )
                }
            except ActionHttpError:
                _LOGGER.warning("Could not load Action.com categories for %s", locale.hreflang)
                self._category_cache = {}
        return self._category_cache

    @staticmethod
    def _category_roots(nodes, selected_categories):
        selected = set(_normalize_profile_values(selected_categories))
        return sorted({
            category.slug.split("/", 1)[0]
            for category in nodes.values()
            if category.slug in selected
        } | {
            category.split("/", 1)[0]
            for category in selected
            if category
        })

    @staticmethod
    def _expand_category_selection(nodes, selected_categories):
        """Expand selected parents so one checkbox controls its whole branch."""
        selected = set(_normalize_profile_values(selected_categories))
        expanded = set(selected)
        for slug in tuple(selected):
            expanded.update(
                child_slug for child_slug in nodes
                if child_slug == slug or child_slug.startswith(slug + "/")
            )
        return sorted(expanded)

    async def async_step_profile_categories(self, user_input=None):
        """Preselect each chosen root and its descendants for individual refinement."""
        draft = self._profile_draft
        if user_input is not None:
            draft[CONF_PROFILE_CATEGORIES] = _normalize_profile_values(
                user_input.get(CONF_PROFILE_CATEGORIES)
            )
            draft.pop(_PROFILE_CATEGORY_ROOTS, None)
            draft.pop(_PROFILE_CATEGORY_ROOTS_INITIAL, None)
            if draft.get(CONF_PROFILE_INCLUDE_DEALS):
                return await self.async_step_profile_weeks()
            return await self._finish_profile()

        nodes = await self._category_options()
        roots = _normalize_profile_values(draft.get(_PROFILE_CATEGORY_ROOTS))
        if not roots:
            roots = self._category_roots(nodes, draft.get(CONF_PROFILE_CATEGORIES, []))
        visible = {
            slug: item
            for slug, item in nodes.items()
            if any(slug == root or slug.startswith(root + "/") for root in roots)
        }
        current = _normalize_profile_values(draft.get(CONF_PROFILE_CATEGORIES))
        initial_roots = set(_normalize_profile_values(
            draft.get(_PROFILE_CATEGORY_ROOTS_INITIAL)
        ))
        added_roots = set(roots) - initial_roots
        if not current:
            selected = set(visible)
        else:
            selected = {slug for slug in current if slug in visible}
            for root in added_roots:
                selected.update(
                    slug for slug in visible
                    if slug == root or slug.startswith(root + "/")
                )
        options = [
            {
                "value": slug,
                "label": ("📁 " if "/" not in slug else "  ↳ ") + item.name,
            }
            for slug, item in visible.items()
        ]
        return self.async_show_form(
            step_id="profile_categories",
            data_schema=vol.Schema({
                vol.Optional(
                    CONF_PROFILE_CATEGORIES,
                    default=sorted(selected),
                ): selector.SelectSelector(selector.SelectSelectorConfig(
                    options=options,
                    multiple=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )),
            }),
        )

    async def async_step_profile_watch(self, user_input=None):
        """Collect keywords and one grouped parent/child category checklist."""
        draft = self._profile_draft
        if user_input is not None:
            draft.update(user_input)
            watches = user_input["product_watch"]
            draft[CONF_PROFILE_INCLUDE_NEW] = "new" in watches
            draft[CONF_PROFILE_INCLUDE_DEALS] = "deals" in watches
            # Accept the legacy root field from older clients while using the
            # combined checklist for all current flows.
            selected = user_input.get(CONF_PROFILE_CATEGORIES)
            if selected is None:
                selected = user_input.get(_PROFILE_CATEGORY_ROOTS, [])
            nodes = await self._category_options() if CONF_PROFILE_CATEGORIES in user_input else {}
            draft[CONF_PROFILE_CATEGORIES] = (
                self._expand_category_selection(nodes, selected)
                if nodes else _normalize_profile_values(selected)
            )
            draft.pop(_PROFILE_CATEGORY_ROOTS, None)
            draft.pop(_PROFILE_CATEGORY_ROOTS_INITIAL, None)
            if draft[CONF_PROFILE_INCLUDE_DEALS]:
                return await self.async_step_profile_weeks()
            return await self._finish_profile()
        nodes = await self._category_options()
        current = draft.get(CONF_PROFILE_CATEGORIES, [])
        if not isinstance(current, list):
            current = _normalize_profile_values(current)
        watches = [key for key, field in (
            ("new", CONF_PROFILE_INCLUDE_NEW), ("deals", CONF_PROFILE_INCLUDE_DEALS)
        ) if draft.get(field, True)]
        schema = vol.Schema({
            vol.Optional(
                CONF_PROFILE_KEYWORDS,
                default=_normalize_profile_values(draft.get(CONF_PROFILE_KEYWORDS)),
            ): selector.SelectSelector(selector.SelectSelectorConfig(
                options=[], multiple=True, custom_value=True,
                mode=selector.SelectSelectorMode.DROPDOWN,
            )),
            vol.Optional(
                CONF_PROFILE_CATEGORIES,
                default=current,
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {
                            "value": item.slug,
                            "label": (
                                ("📁 " if "/" not in item.slug else "   ↳ ")
                                + item.name
                            ),
                        }
                        for item in nodes.values()
                    ],
                    multiple=True, mode=selector.SelectSelectorMode.LIST,
                )
            ),
            vol.Required("product_watch", default=watches): selector.SelectSelector(
                selector.SelectSelectorConfig(options=["new", "deals"], multiple=True,
                    mode=selector.SelectSelectorMode.LIST, translation_key="product_watch")
            ),
            vol.Optional("auto_notify", default=draft.get("auto_notify", False)): bool,
            vol.Optional(
                CONF_PROFILE_ENABLED,
                default=draft.get(CONF_PROFILE_ENABLED, True),
            ): bool,
            vol.Optional(
                CONF_PROFILE_SHOW_IN_PANEL,
                default=draft.get(CONF_PROFILE_SHOW_IN_PANEL, True),
            ): bool,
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


class ActionDiscounterConfigFlow(ProductAlertFlow, config_entries.ConfigFlow, domain=DOMAIN):
    """Handle the guided setup flow for Action.com Non-Food-Discounter."""

    VERSION = 2

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._profiles: list[dict[str, Any]] = []
        self._profile_draft: dict[str, Any] = {}
        self._entry_creation_started = False
        self._pending_credentials: dict[str, str] | None = None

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
        """Return the supported Action.com authentication methods."""
        return ["direct_password", "login"]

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
            "direct_password": "🔐 Sign in directly with HTTPS POST",
            "login": "🍪 Session cookie",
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
        """Connect a session the user obtained by signing in on the Action.com website."""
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

    async def async_step_direct_password(self, user_input=None):
        """Send credentials directly to Action.com's HTTPS login endpoint."""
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
                self._pending_credentials = {"username": email, "password": user_input[CONF_PASSWORD]}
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
            },
        )

    @callback
    def async_remove(self):
        """Release transient resources when a config flow is closed."""
        return None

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
            credential_store = create_store(
                self.hass,
                1,
                f"{DOMAIN}.credentials.{entry.unique_id or entry.entry_id}",
                private=True,
            )
            if self._pending_credentials:
                await credential_store.async_save(self._pending_credentials)
            else:
                await credential_store.async_remove()
            self.hass.config_entries.async_update_entry(
                entry, data={**data, **account_data}, options=options
            )
            return self.async_abort(reason="reconfigure_successful")
        self._data.update(account_data)
        return await self.async_step_settings()

    # ------------------------------ Step 4: general settings ------------------------------
    async def async_step_settings(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Collect store radius / max-stores, then jump into the profile loop."""
        errors: dict[str, str] = {}
        if self._entry_creation_started:
            # Home Assistant can deliver a second mobile submit while the first
            # async_create_entry call is still setting up the config entry. Keep
            # this flow alive: aborting it here makes the first request finish
            # with UnknownFlow after its setup succeeds.
            _LOGGER.debug(
                "Ignoring repeated Action.com settings submit while entry creation is in progress for %s",
                self._data.get(CONF_HREFLANG),
            )
            errors["base"] = "entry_creation_in_progress"
        elif user_input is not None:
            try:
                radius_km = float(user_input[CONF_STORE_RADIUS_KM])
                max_stores = int(user_input[CONF_MAX_STORES])
                if not 1 <= radius_km <= 200 or not 1 <= max_stores <= 20:
                    raise ValueError("Store search values are outside the supported range")
            except (KeyError, TypeError, ValueError, OverflowError):
                _LOGGER.exception("Invalid Action.com store search settings submitted")
                errors["base"] = "store_settings_failed"
            else:
                self._data[CONF_STORE_RADIUS_KM] = radius_km
                self._data[CONF_MAX_STORES] = max_stores
                self._data[CONF_ENABLE_SIDEBAR_PANEL] = bool(
                    user_input.get(CONF_ENABLE_SIDEBAR_PANEL, True)
                )
                _LOGGER.debug(
                    "Accepted Action.com store search settings for %s: radius=%s km, max_stores=%s",
                    self._data[CONF_HREFLANG],
                    radius_km,
                    max_stores,
                )
                if self._data.pop("setup_product_alerts", False):
                    return await self.async_step_add_profile()
                try:
                    return await self._create_action_entry()
                except Exception:
                    _LOGGER.exception(
                        "Could not create Action.com config entry after store search"
                    )
                    errors["base"] = "store_settings_failed"

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_STORE_RADIUS_KM,
                    default=self._data.get(
                        CONF_STORE_RADIUS_KM, DEFAULT_STORE_RADIUS_KM
                    ),
                ): vol.All(vol.Coerce(float), vol.Range(min=1.0, max=200.0)),
                vol.Required(
                    CONF_MAX_STORES,
                    default=self._data.get(CONF_MAX_STORES, DEFAULT_MAX_STORES),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=20)),
                vol.Required(CONF_ENABLE_SIDEBAR_PANEL, default=True): bool,
            }
        )
        return self.async_show_form(step_id="settings", data_schema=schema, errors=errors)

    # ------------------------------ Step 5+: profile loop ------------------------------
    def _profile_locale(self):
        return self._data[CONF_HREFLANG]

    async def _profile_saved(self):
        return await self.async_step_profile_more()

    async def async_step_profile_more(self, user_input=None):
        if self._entry_creation_started:
            _LOGGER.debug(
                "Ignoring repeated Action.com profile submit while entry creation is in progress for %s",
                self._data.get(CONF_HREFLANG),
            )
            return self.async_show_form(
                step_id="profile_more",
                data_schema=vol.Schema({vol.Optional("add_another", default=False): bool}),
                errors={"base": "entry_creation_in_progress"},
            )
        if user_input is not None:
            if user_input.get("add_another"):
                return await self.async_step_add_profile()
            return await self._create_action_entry()
        return self.async_show_form(step_id="profile_more", data_schema=vol.Schema({
            vol.Optional("add_another", default=False): bool,
        }))

    async def _create_action_entry(self):
        """Create at most one entry per Action.com storefront, including retries."""
        self._data[CONF_USER_PROFILES] = self._profiles
        locale = get_locale(self._data[CONF_HREFLANG])
        matching_entries = [
            entry
            for entry in self.hass.config_entries.async_entries(DOMAIN)
            if entry.data.get(CONF_HREFLANG) == locale.hreflang
        ]
        unique_id = f"{DOMAIN}_{locale.hreflang}"
        existing_by_unique_id = self.hass.config_entries.async_entry_for_domain_unique_id(
            DOMAIN, unique_id
        )
        if matching_entries or existing_by_unique_id:
            _LOGGER.warning(
                "Prevented duplicate Action.com config entry for %s; existing entry_id=%s",
                locale.hreflang,
                matching_entries[0].entry_id
                if matching_entries
                else existing_by_unique_id.entry_id,
            )
            return self.async_abort(reason="already_configured")

        # Reassert uniqueness at the commit point. If Home Assistant or the
        # frontend retries this last step after the entry was already written,
        # the flow aborts instead of replacing/duplicating that entry.
        if self.unique_id != unique_id:
            _LOGGER.error(
                "Refusing to create Action.com entry for %s with unexpected unique_id %s",
                locale.hreflang,
                self.unique_id,
            )
            return self.async_abort(reason="already_configured")
        if self._pending_credentials:
            credential_store = create_store(
                self.hass,
                1,
                f"{DOMAIN}.credentials.{unique_id}",
                private=True,
            )
            await credential_store.async_save(self._pending_credentials)
        self._entry_creation_started = True
        _LOGGER.info("Creating Action.com config entry for storefront %s", locale.hreflang)
        return self.async_create_entry(title=f"Action.com ({locale.hreflang})", data=self._data)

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
        menu_options = ["settings", "product_alerts"]
        return self.async_show_menu(step_id="init", menu_options=menu_options)

    async def async_step_product_alerts(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Group all profile operations under one options-flow submenu."""
        return self.async_show_menu(
            step_id="product_alerts",
            menu_options=["add_profile", "edit_profile", "remove_profile"],
        )

    async def async_step_settings(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                radius_km = float(user_input[CONF_STORE_RADIUS_KM])
                max_stores = int(user_input[CONF_MAX_STORES])
                if not 1 <= radius_km <= 200 or not 1 <= max_stores <= 20:
                    raise ValueError("Store search values are outside the supported range")
                merged = dict(self._entry.options)
                merged.update(user_input)
                merged[CONF_STORE_RADIUS_KM] = radius_km
                merged[CONF_MAX_STORES] = max_stores
                merged[CONF_ENABLE_SIDEBAR_PANEL] = bool(
                    user_input.get(
                        CONF_ENABLE_SIDEBAR_PANEL,
                        self._entry.data.get(CONF_ENABLE_SIDEBAR_PANEL, True),
                    )
                )
                merged[CONF_USER_PROFILES] = self._profiles
                return self.async_create_entry(title="", data=merged)
            except (KeyError, TypeError, ValueError, OverflowError):
                _LOGGER.exception("Invalid Action.com store search options submitted")
                errors["base"] = "store_settings_failed"
            except Exception:
                _LOGGER.exception("Could not save Action.com store search options")
                errors["base"] = "store_settings_failed"

        current_radius = self._entry.options.get(
            CONF_STORE_RADIUS_KM,
            self._entry.data.get(CONF_STORE_RADIUS_KM, DEFAULT_STORE_RADIUS_KM),
        )
        current_max = self._entry.options.get(
            CONF_MAX_STORES,
            self._entry.data.get(CONF_MAX_STORES, DEFAULT_MAX_STORES),
        )
        current_panel = self._entry.options.get(
            CONF_ENABLE_SIDEBAR_PANEL,
            self._entry.data.get(CONF_ENABLE_SIDEBAR_PANEL, True),
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_STORE_RADIUS_KM, default=current_radius): vol.All(
                    vol.Coerce(float), vol.Range(min=1.0, max=200.0)
                ),
                vol.Required(CONF_MAX_STORES, default=current_max): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=20)
                ),
                vol.Required(CONF_ENABLE_SIDEBAR_PANEL, default=current_panel): bool,
            }
        )
        return self.async_show_form(step_id="settings", data_schema=schema, errors=errors)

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
                username = str(user_input.get(CONF_USERNAME, "")).strip()
                credential_store = create_store(
                    self.hass,
                    1,
                    f"{DOMAIN}.credentials.{self._entry.unique_id or self._entry.entry_id}",
                    private=True,
                )
                credentials = await credential_store.async_load() or {}
                if cookie:
                    credentials["session_cookie"] = cookie
                    if username:
                        credentials["username"] = username
                else:
                    credentials.pop("session_cookie", None)
                if credentials:
                    await credential_store.async_save(credentials)
                else:
                    await credential_store.async_remove()
                merged = dict(self._entry.options)
                merged[CONF_USER_PROFILES] = self._profiles
                merged[CONF_USERNAME] = username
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
            CONF_PROFILE_KEYWORDS: current.get(CONF_PROFILE_KEYWORDS, []),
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
                label=(
                    p.get(CONF_PROFILE_NICKNAME)
                    or _person_display_name(self.hass, p.get(CONF_PROFILE_PERSON))
                    or p[CONF_PROFILE_ID]
                ),
            )
            for p in self._profiles
            if p.get(CONF_PROFILE_ID)
        ]


def _person_display_name(hass, entity_id: str | None) -> str | None:
    """Prefer the configured person entity's visible name over its entity ID."""
    if not entity_id:
        return None
    state = hass.states.get(entity_id)
    if state is None:
        return None
    return state.attributes.get("friendly_name") or state.name
