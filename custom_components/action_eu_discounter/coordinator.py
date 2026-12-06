"""DataUpdateCoordinator for Action.com Non-Food-Discounter."""

from __future__ import annotations

import asyncio
import logging
from time import time
from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.storage import Store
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
    DEFAULT_MAX_STORES,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_STORE_RADIUS_KM,
    DOMAIN,
)
from .domain.models import (
    LocaleInfo,
    NotificationChannel,
    ReceiptSearchHit,
    UserAlertProfile,
)
from .infrastructure.auth_gateway import ActionWebAuthGateway
from .infrastructure.oauth_device import OAuthDeviceClient, OAuthError
from .infrastructure.app_gateway import ActionAppGateway
from .infrastructure.catalog_gateway import ActionWebCatalogGateway
from .infrastructure.http_client import ActionHttpClient, ActionHttpError
from .infrastructure.locale_registry import get_locale
from .infrastructure.sitemap_discovery import SitemapDiscovery
from .infrastructure.store_gateway import ActionWebStoreGateway
from .infrastructure.store_lookup import StoreCoordinateLookup

_LOGGER = logging.getLogger(__name__)


def _to_tuple(value: Any) -> tuple[str, ...]:
    """Normalize a list-or-CSV-string of strings to a de-whitespaced tuple."""
    if value is None:
        return ()
    if isinstance(value, str):
        value = value.split(",")
    return tuple(str(item).strip() for item in value if str(item).strip())


def _parse_channel(raw: dict[str, Any]) -> NotificationChannel | None:
    """Build a :class:`NotificationChannel` from a stored profile dict, if configured."""
    service = str(raw.get(CONF_PROFILE_NOTIFY_SERVICE) or "").strip()
    if not service:
        return None
    data_template = raw.get(CONF_PROFILE_NOTIFY_DATA) or {}
    if not isinstance(data_template, dict):
        return None
    return NotificationChannel(
        service=service,
        data_template={str(k): str(v) for k, v in data_template.items()},
    )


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
        discovery = SitemapDiscovery(self._http_client)
        # The public app API never receives browser session cookies.
        self._app_gateway = ActionAppGateway(ActionHttpClient(session))
        self._catalog_gateway = ActionWebCatalogGateway(self._http_client, discovery, self._app_gateway)
        # Use a separate transport with no Action.com account cookie for public OSM lookups.
        lookup = StoreCoordinateLookup(ActionHttpClient(session),
            Store(hass, 1, f"{DOMAIN}.store_lookup.{entry.entry_id}"))
        self._store_gateway = ActionWebStoreGateway(self._http_client, discovery, lookup, self._app_gateway)
        self._auth_gateway = ActionWebAuthGateway(
            ActionHttpClient(session), app_gateway=self._app_gateway
        )
        self._oauth_session = session
        self._oauth_storage = Store(hass, 1, f"{DOMAIN}.oauth.{entry.entry_id}", private=True)
        self._oauth_token = None
        self._oauth_lock = asyncio.Lock()
        self._setup_lock = asyncio.Lock()
        self._setup_complete = False
        self._receipt_summaries_cache: list | None = None
        self._receipt_summaries_expires_at = 0.0
        self._receipt_summaries_lock = asyncio.Lock()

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
        # API health telemetry surfaced as a sensor; see ActionApiHealthSensor.
        self.last_successful_fetch: datetime | None = None
        self.last_failure_reason: str | None = None
        self.consecutive_failures: int = 0

    @property
    def locale(self) -> LocaleInfo:
        """Return the resolved and cached LocaleInfo for this config entry."""
        hreflang = self.config_entry.data.get(CONF_HREFLANG, "de-de")
        return get_locale(hreflang)

    @property
    def offer_sources(self) -> dict:
        """Availability of public leaflet product data by offer week."""
        return self._catalog_gateway.offer_sources

    @property
    def offer_periods(self) -> dict:
        """Actual current/next promotion metadata from the public app API."""
        return self._catalog_gateway.offer_periods

    @property
    def is_authenticated(self) -> bool:
        """Return True if customer session authentication succeeded."""
        return self._auth_gateway.is_authenticated

    def get_user_profiles(self) -> list[UserAlertProfile]:
        """Parse configured 1..n user alert profiles from entry options/data.

        A profile is skipped only when it carries no routing identity at all (no nickname,
        no person entity, no id). Keywords and categories may be stored as lists already or
        as comma-separated strings, depending on which flow step wrote them.
        """
        raw_profiles: list[dict[str, Any]] = self.config_entry.options.get(
            CONF_USER_PROFILES,
            self.config_entry.data.get(CONF_USER_PROFILES, []),
        )
        profiles: list[UserAlertProfile] = []
        for raw in raw_profiles:
            profile_id = str(raw.get(CONF_PROFILE_ID) or "").strip()
            nickname = str(raw.get(CONF_PROFILE_NICKNAME) or "").strip()
            person_id = raw.get(CONF_PROFILE_PERSON) or None
            if not (profile_id or nickname or person_id):
                continue
            if not profile_id:
                profile_id = nickname or str(person_id)
            keywords = _to_tuple(raw.get(CONF_PROFILE_KEYWORDS))
            categories = _to_tuple(raw.get(CONF_PROFILE_CATEGORIES))
            channel = _parse_channel(raw)
            profiles.append(
                UserAlertProfile(
                    profile_id=profile_id,
                    nickname=nickname,
                    person_entity_id=person_id,
                    keywords=keywords,
                    categories=categories,
                    include_new_arrivals=bool(raw.get(CONF_PROFILE_INCLUDE_NEW, True)),
                    include_weekly_deals=bool(raw.get(CONF_PROFILE_INCLUDE_DEALS, True)),
                    deal_scope=raw.get(CONF_PROFILE_DEAL_SCOPE, DEAL_SCOPE_CURRENT),
                    channel=channel,
                    notification_actions=tuple(raw.get("notification_actions") or ()),
                    auto_notify=bool(raw.get("auto_notify", False)),
                )
            )
        return profiles

    async def _async_setup(self) -> None:
        """Initialize optional customer authentication before first refresh."""
        async with self._setup_lock:
            if self._setup_complete:
                return
            await self._async_initialize_auth()
            self._setup_complete = True

    async def _async_initialize_auth(self) -> None:
        """Initialize optional customer authentication once per coordinator."""
        initial = self.config_entry.options.get(
            "oauth_token", self.config_entry.data.get("oauth_token"))
        if initial:
            saved = await self._oauth_storage.async_load()
            self._oauth_token = (saved if isinstance(saved, dict)
                                 and saved.get("grant_id") == initial.get("grant_id") else initial)
            try:
                await self._ensure_oauth()
            except (OAuthError, ActionHttpError):
                self._auth_gateway.clear_authentication()
                _LOGGER.warning("Action.com OAuth authorization could not be verified; public features remain enabled")
            return
        await self._oauth_storage.async_remove()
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

    async def _ensure_oauth(self):
        """Refresh OAuth credentials without causing config-entry reloads."""
        if self._oauth_token is None:
            return
        async with self._oauth_lock:
            token = self._oauth_token
            try:
                expires_soon = token["expires_at"] <= time() + 60
                if not expires_soon and self._auth_gateway.is_authenticated:
                    return
                if "auth_implementation" in token:
                    from homeassistant.helpers.config_entry_oauth2_flow import async_get_implementations
                    from .application_credentials import ActionOAuthImplementation

                    implementations = await async_get_implementations(self.hass, DOMAIN)
                    implementation = implementations.get(token["auth_implementation"])
                    if (
                        not isinstance(implementation, ActionOAuthImplementation)
                        or implementation.client_id != token["client_id"]
                    ):
                        raise OAuthError("missing_credentials")
                    client = implementation.client
                else:
                    client = OAuthDeviceClient(
                        self._oauth_session, token["issuer"], token["client_id"]
                    )
                if expires_soon:
                    token = await client.refresh(token)
                    self._oauth_token = token
                    await self._oauth_storage.async_save(token)
                else:
                    await client.verify_user(token["access_token"])
                if not await self._auth_gateway.authenticate_bearer(self.locale, token["access_token"]):
                    raise OAuthError("receipt_api_rejected")
            except (OAuthError, ActionHttpError, KeyError, TypeError) as err:
                self._auth_gateway.clear_authentication()
                raise ActionHttpError("Action.com OAuth session needs reauthorization") from err

    async def _async_update_data(self) -> CatalogSnapshot:
        """Fetch latest Action.com storefront snapshot."""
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
            # Normal refreshes also pass through this guard. This matters when
            # the first refresh is deliberately scheduled in the background
            # after config-entry setup has returned.
            await self._async_setup()
            snapshot = await self._sync_use_case.execute(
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
                    "Action.com upstream asked to retry after %ss for %s",
                    err.retry_after,
                    self.locale.hreflang,
                )
            self.consecutive_failures += 1
            self.last_failure_reason = str(err)
            raise UpdateFailed(f"Failed to update Action.com data: {err}") from err

        self.last_successful_fetch = dt_util.utcnow()
        self.last_failure_reason = None
        self.consecutive_failures = 0
        return snapshot

    async def async_list_receipts(self):
        """Load the customer's receipt index, caching it during an incremental card search."""
        await self._ensure_oauth()
        if self._receipt_summaries_cache is None or time() >= self._receipt_summaries_expires_at:
            async with self._receipt_summaries_lock:
                if self._receipt_summaries_cache is None or time() >= self._receipt_summaries_expires_at:
                    self._receipt_summaries_cache = await self._auth_gateway.fetch_receipt_summaries(
                        self.locale, 0
                    )
                    self._receipt_summaries_expires_at = time() + 60
        return list(self._receipt_summaries_cache)

    async def async_get_receipt(self, summary, include_qr=False):
        """Load a receipt belonging to the current account."""
        await self._ensure_oauth()
        return await self._auth_gateway.fetch_receipt_detail(
            self.locale, summary, include_qr=include_qr
        )

    async def async_get_original_receipt_page(self, summary):
        """Load Action.com's original receipt page for an account receipt."""
        await self._ensure_oauth()
        return await self._auth_gateway.fetch_original_receipt_page(self.locale, summary)

    async def async_search_receipts(
        self,
        query: str,
        max_receipts: int = 50,
    ) -> list[ReceiptSearchHit]:
        """Execute digital receipt search for authenticated customers."""
        await self._ensure_oauth()
        return await self._receipt_search_use_case.execute(
            locale=self.locale,
            query=query,
            max_receipts=max_receipts,
        )

    async def async_search_receipts_report(self, query: str, max_receipts: int = 0):
        """Return receipt matches and scan diagnostics for the response service."""
        await self._ensure_oauth()
        return await self._receipt_search_use_case.execute_report(
            self.locale, query, max_receipts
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
