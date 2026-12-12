"""DataUpdateCoordinator for Action.com Non-Food-Discounter."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from datetime import datetime
from time import time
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
from .compat import create_store
from .const import (
    CONF_HREFLANG,
    CONF_MAX_STORES,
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
from .domain.services import match_products_for_profile
from .infrastructure.app_gateway import ActionAppGateway
from .infrastructure.auth_gateway import ActionWebAuthGateway
from .infrastructure.catalog_gateway import ActionWebCatalogGateway
from .infrastructure.http_client import ActionHttpClient, ActionHttpError
from .infrastructure.locale_registry import get_locale
from .infrastructure.oauth_device import OAuthDeviceClient, OAuthError
from .infrastructure.receipt_api import parse_detail
from .infrastructure.receipt_archive import ReceiptArchive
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
            create_store(hass, 1, f"{DOMAIN}.store_lookup.{entry.entry_id}"))
        self._store_gateway = ActionWebStoreGateway(self._http_client, discovery, lookup, self._app_gateway)
        self._auth_gateway = ActionWebAuthGateway(
            ActionHttpClient(session), app_gateway=self._app_gateway
        )
        self._oauth_session = session
        self._oauth_storage = create_store(
            hass, 1, f"{DOMAIN}.oauth.{entry.entry_id}", private=True
        )
        credential_id = entry.unique_id or entry.entry_id
        self._credential_storage = create_store(
            hass, 1, f"{DOMAIN}.credentials.{credential_id}", private=True
        )
        self._oauth_token = None
        self._oauth_lock = asyncio.Lock()
        self._setup_lock = asyncio.Lock()
        self._setup_complete = False
        self._receipt_summaries_cache: list | None = None
        self._receipt_summaries_expires_at = 0.0
        self._receipt_summaries_lock = asyncio.Lock()
        self._receipt_archive = ReceiptArchive(hass, entry.entry_id)
        self._receipt_archive_ready = False
        self._receipt_membership_checked: set[str] = set()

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
                    enabled=bool(raw.get(CONF_PROFILE_ENABLED, True)),
                    show_in_panel=bool(raw.get(CONF_PROFILE_SHOW_IN_PANEL, False)),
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
            if not self._receipt_archive_ready:
                await self._receipt_archive.async_initialize()
                self._receipt_archive_ready = True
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
        credentials = await self._credential_storage.async_load() or {}
        if CONF_USERNAME in self.config_entry.options:
            username = self.config_entry.options.get(CONF_USERNAME) or None
        else:
            username = (
                credentials.get("username")
                or self.config_entry.data.get(CONF_USERNAME)
            )
        password = credentials.get("password")
        if CONF_SESSION_COOKIE in self.config_entry.options:
            # An explicit cookie saved by the options flow must supersede a stale
            # private copy. An empty value is also meaningful: it clears the old one.
            session_cookie = self.config_entry.options.get(CONF_SESSION_COOKIE) or None
        else:
            session_cookie = (
                credentials.get("session_cookie")
                or self.config_entry.data.get(CONF_SESSION_COOKIE)
            )

        session_check_error = None
        if session_cookie:
            current_cookie = str(session_cookie)
            try:
                rotated_cookie = await self._auth_gateway.refresh_session_cookie(
                    self.locale, current_cookie
                )
            except ActionHttpError as err:
                _LOGGER.debug("Action.com token refresh unavailable: %s", err)
                rotated_cookie = None
            if rotated_cookie:
                current_cookie = rotated_cookie
            try:
                authenticated = await self._auth_gateway.authenticate(
                    self.locale, username, None, current_cookie
                )
            except ActionHttpError as err:
                session_check_error = err
                _LOGGER.warning(
                    "Action.com could not verify the saved receipt session for %s "
                    "because its API returned an error (status=%s); saved credentials are retained",
                    self.locale.hreflang,
                    err.status or "unknown",
                )
            else:
                if authenticated:
                    await self._save_session_cookie(current_cookie, session_cookie)
                    return

        if username and password:
            from .infrastructure.direct_login import DirectLoginClient, DirectLoginError

            try:
                result = await DirectLoginClient(self._oauth_session).login(
                    str(username), str(password), self.locale.hreflang
                )
                if await self._auth_gateway.authenticate(
                    self.locale, str(username), None, result.cookie_header
                ):
                    await self._save_session_cookie(result.cookie_header, session_cookie)
                    _LOGGER.info(
                        "Restored Action.com receipt authentication for %s",
                        self.locale.hreflang,
                    )
                    return
            except (DirectLoginError, ActionHttpError) as err:
                _LOGGER.warning(
                    "Automatic Action.com sign-in failed for %s (%s); public features remain available",
                    self.locale.hreflang,
                    type(err).__name__,
                )

        if (session_cookie or password) and session_check_error is None:
            _LOGGER.warning(
                "Action.com receipt session could not be restored for %s; reconfigure the account to sign in again",
                self.locale.hreflang,
            )

    async def _save_session_cookie(self, cookie: str, previous: str | None) -> None:
        """Persist rotated cookies privately without reloading the config entry."""
        if cookie == previous:
            return
        credentials = await self._credential_storage.async_load() or {}
        credentials["session_cookie"] = cookie
        await self._credential_storage.async_save(credentials)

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
                    from homeassistant.helpers.config_entry_oauth2_flow import (
                        async_get_implementations,
                    )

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
            _LOGGER.debug(
                "Action.com catalog snapshot for %s: new=%d deals=%d categories=%d "
                "stores=%d favorites=%d profiles=%d matches=%d authenticated=%s "
                "offer_periods=%s offer_sources=%s",
                self.locale.hreflang,
                len(snapshot.new_arrivals),
                len(snapshot.weekly_deals),
                len(snapshot.categories),
                len(snapshot.stores),
                len(snapshot.favorites),
                len(self.get_user_profiles()),
                sum(len(matches) for matches in snapshot.user_matches.values()),
                self.is_authenticated,
                sorted(self.offer_periods),
                self.offer_sources,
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

    async def async_refetch_missing_images(self) -> int:
        """Refresh only absent catalog images and publish the enriched snapshot."""
        snapshot = self.data
        if snapshot is None:
            return 0
        new_count = len(snapshot.new_arrivals)
        enriched = await self._catalog_gateway.enrich_missing_images(
            self.locale, [*snapshot.new_arrivals, *snapshot.weekly_deals]
        )
        new_arrivals = enriched[:new_count]
        weekly_deals = enriched[new_count:]
        before = [*snapshot.new_arrivals, *snapshot.weekly_deals]
        after = [*new_arrivals, *weekly_deals]
        changed = sum(
            bool(old.image_url is None and new.image_url)
            for old, new in zip(before, after, strict=True)
        )
        if not changed:
            return 0
        products = [*new_arrivals, *weekly_deals]
        profiles = self.get_user_profiles()
        matches = {
            profile.profile_id: match_products_for_profile(products, profile)
            for profile in profiles
        }
        self.async_set_updated_data(replace(
            snapshot,
            new_arrivals=new_arrivals,
            weekly_deals=weekly_deals,
            user_matches=matches,
        ))
        return changed

    async def async_list_receipts(self, *, force_refresh: bool = False):
        """Merge newly discovered receipts with the local two-year receipt archive."""
        await self._ensure_oauth()
        if force_refresh:
            self._receipt_summaries_cache = None
            self._receipt_summaries_expires_at = 0.0
        if self._receipt_summaries_cache is None or time() >= self._receipt_summaries_expires_at:
            async with self._receipt_summaries_lock:
                if self._receipt_summaries_cache is None or time() >= self._receipt_summaries_expires_at:
                    if not self._receipt_archive_ready:
                        await self._receipt_archive.async_initialize()
                        self._receipt_archive_ready = True
                    cached = await self._receipt_archive.async_summaries()
                    cached_ids = await self._receipt_archive.async_receipt_ids()
                    discovered = []
                    if self._auth_gateway.is_authenticated:
                        try:
                            discovered = await self._auth_gateway.fetch_receipt_summaries(
                                self.locale, 0, stop_on_ids=cached_ids
                            )
                        except ActionHttpError:
                            if not cached:
                                raise
                            _LOGGER.warning(
                                "Action.com receipt list unavailable; using %s archived receipts",
                                len(cached),
                            )
                    elif not cached:
                        raise PermissionError("Action.com account authentication is required")
                    merged = {item.receipt_id: item for item in cached}
                    merged.update({item.receipt_id: item for item in discovered})
                    self._receipt_summaries_cache = sorted(
                        merged.values(),
                        key=lambda item: (
                            item.purchase_date,
                            getattr(item, "purchase_time", None) or "",
                            item.receipt_id,
                        ),
                        reverse=True,
                    )
                    self._receipt_summaries_expires_at = time() + 60
        return list(self._receipt_summaries_cache)

    async def async_list_archived_receipts(self, *, ensure_auth: bool = True):
        """List locally archived receipts even when the Action.com session is offline."""
        if ensure_auth:
            await self._ensure_oauth()
        if not self._receipt_archive_ready:
            await self._receipt_archive.async_initialize()
            self._receipt_archive_ready = True
        return await self._receipt_archive.async_summaries()

    async def async_archived_receipt_ids(self) -> set[str]:
        """Return IDs whose original Action.com payload is saved in SQLite."""
        if not self._receipt_archive_ready:
            await self._receipt_archive.async_initialize()
            self._receipt_archive_ready = True
        return await self._receipt_archive.async_receipt_ids()

    async def async_get_receipt(self, summary, include_qr=False):
        """Load one receipt from SQLite or capture and save it from Action.com."""
        await self._ensure_oauth()
        if not self._receipt_archive_ready:
            await self._receipt_archive.async_initialize()
            self._receipt_archive_ready = True

        payload = await self._receipt_archive.async_get_payload(summary.receipt_id)
        if payload is not None:
            detail = parse_detail(summary, payload)
            if not include_qr or not self._auth_gateway.is_authenticated:
                return detail
            if detail.barcode and (
                detail.membership_id
                or summary.receipt_id in self._receipt_membership_checked
            ):
                return detail

        if not self._auth_gateway.is_authenticated:
            raise PermissionError("Action.com account authentication is required")

        detail, payload = await self._auth_gateway.fetch_receipt_record(
            self.locale, summary, include_qr=include_qr
        )
        if include_qr:
            self._receipt_membership_checked.add(summary.receipt_id)
        await self._receipt_archive.async_save(detail.summary, payload)
        return detail

    async def async_delete_receipt_archive(self) -> None:
        """Delete all archived receipt data for this config entry."""
        await self._receipt_archive.async_delete()
        self._receipt_summaries_cache = None
        self._receipt_summaries_expires_at = 0.0
        self._receipt_archive_ready = False
        self._receipt_membership_checked.clear()

    async def async_search_receipts(
        self,
        query: str,
        max_receipts: int = 50,
    ) -> list[ReceiptSearchHit]:
        """Execute digital receipt search for authenticated customers."""
        report = await self.async_search_receipts_report(query, max_receipts)
        return report.hits

    async def async_search_receipts_report(
        self,
        query: str,
        max_receipts: int = 0,
        *,
        on_summaries=None,
        on_progress=None,
    ):
        """Return receipt matches and scan diagnostics for the response service."""
        await self._ensure_oauth()
        if not self._receipt_archive_ready:
            await self._receipt_archive.async_initialize()
            self._receipt_archive_ready = True

        async def archive_receipt(summary, payload):
            await self._receipt_archive.async_save(summary, payload)

        return await self._receipt_search_use_case.execute_report(
            self.locale,
            query,
            max_receipts,
            on_receipt=archive_receipt,
            on_summaries=on_summaries,
            on_progress=on_progress,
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
