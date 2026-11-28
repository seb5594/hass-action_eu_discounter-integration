"""DataUpdateCoordinator for Action Discounter."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .application.use_cases import (
    CatalogSnapshot,
    SearchReceiptsUseCase,
    SyncCatalogAndDealsUseCase,
)
from .const import (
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
    DEFAULT_MAX_STORES,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_STORE_RADIUS_KM,
    DOMAIN,
)
from .domain.models import LocaleInfo, ReceiptSearchHit, UserAlertProfile
from .infrastructure.auth_gateway import ActionWebAuthGateway
from .infrastructure.catalog_gateway import ActionWebCatalogGateway
from .infrastructure.http_client import ActionHttpClient, ActionHttpError
from .infrastructure.locale_registry import get_locale
from .infrastructure.store_gateway import ActionWebStoreGateway

_LOGGER = logging.getLogger(__name__)


class ActionDataUpdateCoordinator(DataUpdateCoordinator[CatalogSnapshot]):
    """Coordinates periodic storefront, store, recall, and user-alert updates."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=DEFAULT_SCAN_INTERVAL,
            config_entry=entry,
        )
        session = async_get_clientsession(hass)
        self._http_client = ActionHttpClient(session)
        self._catalog_gateway = ActionWebCatalogGateway(self._http_client)
        self._store_gateway = ActionWebStoreGateway(self._http_client)
        self._auth_gateway = ActionWebAuthGateway(self._http_client)

        self._sync_use_case = SyncCatalogAndDealsUseCase(
            catalog_gateway=self._catalog_gateway,
            recall_gateway=self._catalog_gateway,
            store_gateway=self._store_gateway,
            auth_gateway=self._auth_gateway,
            account_gateway=self._auth_gateway,
        )
        self._receipt_search_use_case = SearchReceiptsUseCase(
            auth_gateway=self._auth_gateway,
            account_gateway=self._auth_gateway,
        )

    @property
    def locale(self) -> LocaleInfo:
        """Return the resolved and cached LocaleInfo for this config entry."""
        hreflang = self.config_entry.data.get(CONF_HREFLANG, "de-de")
        return get_locale(hreflang)

    @property
    def is_authenticated(self) -> bool:
        """Return True if customer session authentication succeeded."""
        return self._auth_gateway.is_authenticated

    def get_user_profiles(self) -> list[UserAlertProfile]:
        """Parse configured 1..n person alert profiles from entry options/data."""
        raw_profiles: list[dict[str, Any]] = self.config_entry.options.get(
            CONF_USER_PROFILES,
            self.config_entry.data.get(CONF_USER_PROFILES, []),
        )
        profiles: list[UserAlertProfile] = []
        for raw in raw_profiles:
            person_id = raw.get(CONF_PROFILE_PERSON)
            if not person_id:
                continue
            keywords = tuple(
                k.strip() for k in raw.get(CONF_PROFILE_KEYWORDS, []) if str(k).strip()
            )
            categories = tuple(
                c.strip() for c in raw.get(CONF_PROFILE_CATEGORIES, []) if str(c).strip()
            )
            profiles.append(
                UserAlertProfile(
                    person_entity_id=person_id,
                    keywords=keywords,
                    categories=categories,
                    include_new_arrivals=bool(raw.get(CONF_PROFILE_INCLUDE_NEW, True)),
                    include_weekly_deals=bool(raw.get(CONF_PROFILE_INCLUDE_DEALS, True)),
                    deal_scope=raw.get(CONF_PROFILE_DEAL_SCOPE, DEAL_SCOPE_CURRENT),
                )
            )
        return profiles

    async def _async_setup(self) -> None:
        """Initialize optional customer authentication before first refresh."""
        username = self.config_entry.options.get(
            CONF_USERNAME,
            self.config_entry.data.get(CONF_USERNAME),
        )
        password = self.config_entry.options.get(
            CONF_PASSWORD,
            self.config_entry.data.get(CONF_PASSWORD),
        )
        session_cookie = self.config_entry.options.get(
            CONF_SESSION_COOKIE,
            self.config_entry.data.get(CONF_SESSION_COOKIE),
        )
        if username or session_cookie:
            await self._auth_gateway.authenticate(
                locale=self.locale,
                username=username,
                password=password,
                session_cookie=session_cookie,
            )

    async def _async_update_data(self) -> CatalogSnapshot:
        """Fetch latest Action storefront snapshot."""
        home_lat, home_lon = self._get_home_coordinates()
        radius_km = float(
            self.config_entry.options.get(
                CONF_STORE_RADIUS_KM,
                self.config_entry.data.get(CONF_STORE_RADIUS_KM, DEFAULT_STORE_RADIUS_KM),
            )
        )
        max_stores = int(
            self.config_entry.options.get(
                CONF_MAX_STORES,
                self.config_entry.data.get(CONF_MAX_STORES, DEFAULT_MAX_STORES),
            )
        )

        try:
            return await self._sync_use_case.execute(
                locale=self.locale,
                home_lat=home_lat,
                home_lon=home_lon,
                radius_km=radius_km,
                max_stores=max_stores,
                profiles=self.get_user_profiles(),
                now=dt_util.now(),
            )
        except ActionHttpError as err:
            # ``UpdateFailed`` does not accept a retry hint; the coordinator applies its
            # own exponential backoff. ``retry_after`` is surfaced in the log for operators.
            if err.retry_after:
                _LOGGER.debug(
                    "Action upstream asked to retry after %ss for %s",
                    err.retry_after,
                    self.locale.hreflang,
                )
            raise UpdateFailed(f"Failed to update Action data: {err}") from err

    async def async_search_receipts(
        self,
        query: str,
        max_receipts: int = 50,
    ) -> list[ReceiptSearchHit]:
        """Execute digital receipt search for authenticated customers."""
        return await self._receipt_search_use_case.execute(
            locale=self.locale,
            query=query,
            max_receipts=max_receipts,
        )

    def _get_home_coordinates(self) -> tuple[float, float]:
        """Read Home Assistant zone.home coordinates, falling back to core config."""
        home_state = self.hass.states.get("zone.home")
        if home_state:
            lat = home_state.attributes.get("latitude")
            lon = home_state.attributes.get("longitude")
            if lat is not None and lon is not None:
                return float(lat), float(lon)
        return float(self.hass.config.latitude), float(self.hass.config.longitude)
