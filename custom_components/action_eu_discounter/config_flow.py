"""ConfigFlow and OptionsFlow for Action Discounter."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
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
    CONF_PROFILE_INCLUDE_DEALS,
    CONF_PROFILE_INCLUDE_NEW,
    CONF_PROFILE_KEYWORDS,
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


def _locale_options() -> list[selector.SelectOptionDict]:
    """Build selectable dropdown options for all 20 Action hrefLang storefronts."""
    return [
        selector.SelectOptionDict(
            value=loc.hreflang,
            label=f"{loc.country_name} ({loc.hreflang})",
        )
        for loc in sorted(LOCALE_REGISTRY.values(), key=lambda item: item.country_name)
    ]


class ActionDiscounterConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle initial setup flow for Action Discounter."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> ActionDiscounterOptionsFlow:
        return ActionDiscounterOptionsFlow(config_entry)

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Step 1: Select regional hrefLang storefront (auto-detected via zone.home)."""
        if user_input is not None:
            hreflang = user_input[CONF_HREFLANG]
            locale = get_locale(hreflang)
            await self.async_set_unique_id(f"{DOMAIN}_{locale.hreflang}")
            self._abort_if_unique_id_configured()

            self._data = {
                CONF_HREFLANG: locale.hreflang,
                CONF_COUNTRY_CODE: locale.country_code,
                CONF_STORE_RADIUS_KM: user_input[CONF_STORE_RADIUS_KM],
                CONF_MAX_STORES: user_input[CONF_MAX_STORES],
                CONF_USERNAME: user_input.get(CONF_USERNAME, ""),
                CONF_PASSWORD: user_input.get(CONF_PASSWORD, ""),
                CONF_SESSION_COOKIE: user_input.get(CONF_SESSION_COOKIE, ""),
                CONF_USER_PROFILES: [],
            }
            return await self.async_step_add_profile()

        home_state = self.hass.states.get("zone.home")
        home_lat = (
            home_state.attributes.get("latitude")
            if home_state
            else self.hass.config.latitude
        )
        home_lon = (
            home_state.attributes.get("longitude")
            if home_state
            else self.hass.config.longitude
        )
        suggested_hreflang = resolve_hreflang_from_context(
            home_lat=home_lat,
            home_lon=home_lon,
            core_country=self.hass.config.country,
            core_language=self.hass.config.language,
            time_zone=self.hass.config.time_zone,
        )

        schema = vol.Schema(
            {
                vol.Required(CONF_HREFLANG, default=suggested_hreflang): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=_locale_options(),
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(CONF_STORE_RADIUS_KM, default=DEFAULT_STORE_RADIUS_KM): vol.All(
                    vol.Coerce(float), vol.Range(min=1.0, max=200.0)
                ),
                vol.Required(CONF_MAX_STORES, default=DEFAULT_MAX_STORES): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=20)
                ),
                vol.Optional(CONF_USERNAME, default=""): str,
                vol.Optional(CONF_PASSWORD, default=""): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
                vol.Optional(CONF_SESSION_COOKIE, default=""): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_add_profile(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        """Step 2: Configure 1..n Home Assistant person alert profiles (optional)."""
        if user_input is not None:
            person_entity = user_input.get(CONF_PROFILE_PERSON)
            if person_entity:
                keywords = [
                    kw.strip()
                    for kw in user_input.get(CONF_PROFILE_KEYWORDS, "").split(",")
                    if kw.strip()
                ]
                categories = [
                    cat.strip()
                    for cat in user_input.get(CONF_PROFILE_CATEGORIES, "").split(",")
                    if cat.strip()
                ]
                self._data[CONF_USER_PROFILES].append(
                    {
                        CONF_PROFILE_PERSON: person_entity,
                        CONF_PROFILE_KEYWORDS: keywords,
                        CONF_PROFILE_CATEGORIES: categories,
                        CONF_PROFILE_INCLUDE_NEW: user_input.get(CONF_PROFILE_INCLUDE_NEW, True),
                        CONF_PROFILE_INCLUDE_DEALS: user_input.get(
                            CONF_PROFILE_INCLUDE_DEALS, True
                        ),
                        CONF_PROFILE_DEAL_SCOPE: user_input.get(
                            CONF_PROFILE_DEAL_SCOPE, DEAL_SCOPE_CURRENT
                        ),
                    }
                )
            if user_input.get("add_another"):
                return await self.async_step_add_profile()

            locale = get_locale(self._data[CONF_HREFLANG])
            return self.async_create_entry(
                title=f"Action ({locale.hreflang})",
                data=self._data,
            )

        schema = vol.Schema(
            {
                vol.Optional(CONF_PROFILE_PERSON): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="person")
                ),
                vol.Optional(CONF_PROFILE_KEYWORDS, default=""): str,
                vol.Optional(CONF_PROFILE_CATEGORIES, default=""): str,
                vol.Optional(CONF_PROFILE_INCLUDE_NEW, default=True): bool,
                vol.Optional(CONF_PROFILE_INCLUDE_DEALS, default=True): bool,
                vol.Optional(CONF_PROFILE_DEAL_SCOPE, default=DEAL_SCOPE_CURRENT): (
                    selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(
                                    value=DEAL_SCOPE_CURRENT,
                                    label="Current week only",
                                ),
                                selector.SelectOptionDict(
                                    value=DEAL_SCOPE_CURRENT_AND_NEXT,
                                    label="Current and next week",
                                ),
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                ),
                vol.Optional("add_another", default=False): bool,
            }
        )
        return self.async_show_form(step_id="add_profile", data_schema=schema)


class ActionDiscounterOptionsFlow(config_entries.OptionsFlow):
    """Manage store radius, account credentials, and 1..n person profiles."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._entry = config_entry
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
        return self.async_show_menu(
            step_id="init",
            menu_options=["settings", "add_profile", "remove_profile"],
        )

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
                vol.Optional(
                    CONF_USERNAME,
                    default=self._entry.options.get(
                        CONF_USERNAME, self._entry.data.get(CONF_USERNAME, "")
                    ),
                ): str,
                vol.Optional(
                    CONF_SESSION_COOKIE,
                    default=self._entry.options.get(
                        CONF_SESSION_COOKIE, self._entry.data.get(CONF_SESSION_COOKIE, "")
                    ),
                ): str,
            }
        )
        return self.async_show_form(step_id="settings", data_schema=schema)

    async def async_step_add_profile(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        if user_input is not None:
            person_entity = user_input[CONF_PROFILE_PERSON]
            keywords = [
                kw.strip()
                for kw in user_input.get(CONF_PROFILE_KEYWORDS, "").split(",")
                if kw.strip()
            ]
            categories = [
                cat.strip()
                for cat in user_input.get(CONF_PROFILE_CATEGORIES, "").split(",")
                if cat.strip()
            ]
            self._profiles = [
                p for p in self._profiles if p.get(CONF_PROFILE_PERSON) != person_entity
            ]
            self._profiles.append(
                {
                    CONF_PROFILE_PERSON: person_entity,
                    CONF_PROFILE_KEYWORDS: keywords,
                    CONF_PROFILE_CATEGORIES: categories,
                    CONF_PROFILE_INCLUDE_NEW: user_input.get(CONF_PROFILE_INCLUDE_NEW, True),
                    CONF_PROFILE_INCLUDE_DEALS: user_input.get(CONF_PROFILE_INCLUDE_DEALS, True),
                    CONF_PROFILE_DEAL_SCOPE: user_input.get(
                        CONF_PROFILE_DEAL_SCOPE, DEAL_SCOPE_CURRENT
                    ),
                }
            )
            merged = dict(self._entry.options)
            merged[CONF_USER_PROFILES] = self._profiles
            return self.async_create_entry(title="", data=merged)

        schema = vol.Schema(
            {
                vol.Required(CONF_PROFILE_PERSON): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="person")
                ),
                vol.Optional(CONF_PROFILE_KEYWORDS, default=""): str,
                vol.Optional(CONF_PROFILE_CATEGORIES, default=""): str,
                vol.Optional(CONF_PROFILE_INCLUDE_NEW, default=True): bool,
                vol.Optional(CONF_PROFILE_INCLUDE_DEALS, default=True): bool,
                vol.Optional(CONF_PROFILE_DEAL_SCOPE, default=DEAL_SCOPE_CURRENT): (
                    selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(
                                    value=DEAL_SCOPE_CURRENT,
                                    label="Current week only",
                                ),
                                selector.SelectOptionDict(
                                    value=DEAL_SCOPE_CURRENT_AND_NEXT,
                                    label="Current and next week",
                                ),
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                ),
            }
        )
        return self.async_show_form(step_id="add_profile", data_schema=schema)

    async def async_step_remove_profile(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        if user_input is not None:
            target = user_input.get(CONF_PROFILE_PERSON)
            self._profiles = [p for p in self._profiles if p.get(CONF_PROFILE_PERSON) != target]
            merged = dict(self._entry.options)
            merged[CONF_USER_PROFILES] = self._profiles
            return self.async_create_entry(title="", data=merged)

        options = [
            selector.SelectOptionDict(
                value=p[CONF_PROFILE_PERSON],
                label=p[CONF_PROFILE_PERSON],
            )
            for p in self._profiles
            if p.get(CONF_PROFILE_PERSON)
        ]
        if not options:
            return self.async_abort(reason="no_profiles")

        schema = vol.Schema(
            {
                vol.Required(CONF_PROFILE_PERSON): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options)
                )
            }
        )
        return self.async_show_form(step_id="remove_profile", data_schema=schema)
