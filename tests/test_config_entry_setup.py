"""Exercise the complete config flow and config-entry setup without Action.com."""

from __future__ import annotations

from datetime import datetime

import pytest

pytest.importorskip("homeassistant")

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er
from homeassistant.loader import DATA_CUSTOM_COMPONENTS, Integration

from custom_components.action_eu_discounter.application.use_cases import (
    CatalogSnapshot,
    SyncCatalogAndDealsUseCase,
)
from custom_components.action_eu_discounter.const import (
    CONF_ENABLE_STORE_ZONES,
    CONF_HREFLANG,
    CONF_MAX_STORES,
    CONF_PASSWORD,
    CONF_SESSION_COOKIE,
    CONF_STORE_RADIUS_KM,
    CONF_USERNAME,
    DOMAIN,
)
from custom_components.action_eu_discounter.domain.models import StoreLocation
from custom_components.action_eu_discounter.domain.services import (
    compute_weekly_deal_window,
)
from custom_components.action_eu_discounter.infrastructure.direct_login import (
    DirectLoginResult,
)

pytestmark = pytest.mark.asyncio


@pytest.fixture
def enable_action_custom_integration(hass: HomeAssistant) -> None:
    """Register this checkout with HA's integration loader for a real flow test."""
    import custom_components

    integration = Integration.resolve_from_root(hass, custom_components, DOMAIN)
    assert integration is not None
    hass.data[DATA_CUSTOM_COMPONENTS] = {DOMAIN: integration}


def _snapshot(locale, now: datetime, stores=()) -> CatalogSnapshot:
    """Return a valid empty catalog for a network-free first coordinator refresh."""
    return CatalogSnapshot(
        locale=locale,
        deal_period=compute_weekly_deal_window(now),
        categories=[],
        moments=[],
        new_arrivals=[],
        weekly_deals=[],
        recalls=[],
        stores=list(stores),
        favorites=[],
        user_matches={},
    )


def _assert_platform_entities_created(hass: HomeAssistant, entry_id: str) -> None:
    """Verify sensor and binary sensor platforms reached entity registration."""
    registry = er.async_get(hass)
    platforms = {
        entity.domain
        for entity in registry.entities.values()
        if entity.config_entry_id == entry_id
    }
    assert {"sensor", "binary_sensor"} <= platforms


async def _install_setup_mocks(hass, monkeypatch, *, refresh_error=None, stores=()):
    """Replace Action.com I/O and nonessential startup side effects."""
    from homeassistant.components import frontend
    from homeassistant.components.frontend import (
        DATA_EXTRA_JS_URL_ES5,
        DATA_EXTRA_MODULE_URL,
    )

    async def execute(self, *, locale, now, **kwargs):
        if refresh_error is not None:
            raise refresh_error
        return _snapshot(locale, now, stores)

    async def successful_setup(*args, **kwargs):
        return True

    monkeypatch.setattr(SyncCatalogAndDealsUseCase, "execute", execute)
    # The test runner installs Home Assistant Core without the separately shipped
    # frontend package. These stubs stand in for the frontend dependency and its
    # custom-card registration; config entry setup and every integration platform
    # still run through Home Assistant's real config-entry manager.
    monkeypatch.setattr(frontend, "async_setup", successful_setup)
    # The pip Core test package omits the separately distributed frontend assets.
    # Keep the integration's own async_setup real while providing the URL managers
    # normally initialized by frontend.async_setup.
    hass.data[DATA_EXTRA_MODULE_URL] = set()
    hass.data[DATA_EXTRA_JS_URL_ES5] = set()
    forwarded_snapshots = []
    original_forward = hass.config_entries.async_forward_entry_setups

    async def record_forward(entry, platforms):
        forwarded_snapshots.append(entry.runtime_data.data)
        return await original_forward(entry, platforms)

    monkeypatch.setattr(
        hass.config_entries, "async_forward_entry_setups", record_forward
    )
    return forwarded_snapshots


async def _create_entry(hass, *, account_login=False, settings=None):
    """Complete the real UI flow with mocked storefront login when requested."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] == "form"
    flow_id = result["flow_id"]

    result = await hass.config_entries.flow.async_configure(
        flow_id,
        user_input={CONF_HREFLANG: "de-de", "setup_product_alerts": False},
    )
    assert result["type"] == "menu"
    next_step = "direct_password" if account_login else "settings"
    result = await hass.config_entries.flow.async_configure(
        flow_id, user_input={"next_step_id": next_step}
    )

    if account_login:
        assert result["step_id"] == "direct_password"
        result = await hass.config_entries.flow.async_configure(
            flow_id,
            user_input={
                CONF_USERNAME: "user@example.com",
                CONF_PASSWORD: "test-only-password",
            },
        )
        assert result["step_id"] == "settings"

    assert result["step_id"] == "settings"
    return await hass.config_entries.flow.async_configure(
        flow_id,
        user_input={CONF_STORE_RADIUS_KM: 25.0, CONF_MAX_STORES: 5, **(settings or {})},
    )


async def test_free_config_flow_creates_a_loaded_entry(
    hass: HomeAssistant, monkeypatch, enable_action_custom_integration
):
    """The no-account branch creates an entry and sets up every HA platform."""
    forwarded_snapshots = await _install_setup_mocks(hass, monkeypatch)

    result = await _create_entry(hass)
    await hass.async_block_till_done()

    assert result["type"] == "create_entry"
    entries = hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 1
    assert entries[0].state is ConfigEntryState.LOADED
    assert entries[0].runtime_data.data is not None
    assert entries[0].runtime_data.last_update_success is True
    assert forwarded_snapshots and forwarded_snapshots[0] is not None
    _assert_platform_entities_created(hass, entries[0].entry_id)


def _nearby_store() -> StoreLocation:
    return StoreLocation(
        store_id="1234",
        name="Action Teststadt",
        street="Hauptstrasse 1",
        postal_code="12345",
        city="Teststadt",
        country_code="DE",
        latitude=50.11,
        longitude=8.68,
        store_url="",
    )


def _action_zone_names(hass: HomeAssistant) -> list[str]:
    return [
        state.name
        for state in hass.states.async_all("zone")
        if state.name.startswith("Action.com ")
    ]


async def test_store_zones_are_not_created_by_default(
    hass: HomeAssistant, monkeypatch, enable_action_custom_integration
):
    """Active store zones change presence, so setup must not add them unasked."""
    await _install_setup_mocks(hass, monkeypatch, stores=[_nearby_store()])

    result = await _create_entry(hass)
    await hass.async_block_till_done()

    assert result["type"] == "create_entry"
    assert result["data"][CONF_ENABLE_STORE_ZONES] is False
    assert _action_zone_names(hass) == []


async def test_store_zones_follow_the_opt_in_and_opt_out(
    hass: HomeAssistant, monkeypatch, enable_action_custom_integration
):
    """Opting in creates the zone; opting out in the options removes it again."""
    await _install_setup_mocks(hass, monkeypatch, stores=[_nearby_store()])

    await _create_entry(hass, settings={CONF_ENABLE_STORE_ZONES: True})
    await hass.async_block_till_done()
    assert _action_zone_names(hass) == ["Action.com Teststadt Hauptstrasse 1 (1234)"]

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"next_step_id": "settings"}
    )
    assert result["step_id"] == "settings"
    await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            CONF_STORE_RADIUS_KM: 25.0,
            CONF_MAX_STORES: 5,
            CONF_ENABLE_STORE_ZONES: False,
        },
    )
    await hass.async_block_till_done()
    assert _action_zone_names(hass) == []


async def test_direct_login_config_flow_creates_a_loaded_entry(
    hass: HomeAssistant, monkeypatch, enable_action_custom_integration
):
    """A validated direct-login session is stored and the entry loads successfully."""
    forwarded_snapshots = await _install_setup_mocks(hass, monkeypatch)

    from custom_components.action_eu_discounter.infrastructure.direct_login import (
        DirectLoginClient,
    )

    async def fake_login(self, email, password, hreflang):
        return DirectLoginResult(
            cookie_header="session=test-cookie", account_label=email.lower()
        )

    monkeypatch.setattr(DirectLoginClient, "login", fake_login)

    from custom_components.action_eu_discounter.infrastructure.auth_gateway import (
        ActionWebAuthGateway,
    )

    async def fake_authenticate(
        self, locale, username=None, password=None, session_cookie=None
    ):
        self._authenticated = session_cookie == "session=test-cookie"
        return self._authenticated

    monkeypatch.setattr(ActionWebAuthGateway, "authenticate", fake_authenticate)

    result = await _create_entry(hass, account_login=True)
    await hass.async_block_till_done()

    assert result["type"] == "create_entry"
    entries = hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 1
    assert entries[0].state is ConfigEntryState.LOADED
    assert entries[0].data[CONF_SESSION_COOKIE] == "session=test-cookie"
    assert CONF_PASSWORD not in entries[0].data
    assert CONF_PASSWORD not in entries[0].options
    assert entries[0].runtime_data.is_authenticated is True
    assert forwarded_snapshots and forwarded_snapshots[0] is not None
    _assert_platform_entities_created(hass, entries[0].entry_id)

    from homeassistant.helpers.storage import Store

    credentials = await Store(
        hass, 1, f"{DOMAIN}.credentials.{entries[0].unique_id}", private=True
    ).async_load()
    assert credentials == {
        "username": "user@example.com",
        "password": "test-only-password",
    }


async def test_entry_remains_loaded_if_first_refresh_is_not_ready(
    hass: HomeAssistant, monkeypatch, enable_action_custom_integration
):
    """A temporary Action.com outage sets up entities and queues a retry."""
    forwarded_snapshots = await _install_setup_mocks(
        hass, monkeypatch, refresh_error=ConfigEntryNotReady("temporary outage")
    )

    from custom_components.action_eu_discounter.coordinator import (
        ActionDataUpdateCoordinator,
    )

    async def no_op_refresh(self):
        return None

    monkeypatch.setattr(
        ActionDataUpdateCoordinator, "async_request_refresh", no_op_refresh
    )

    result = await _create_entry(hass)
    await hass.async_block_till_done()

    assert result["type"] == "create_entry"
    entries = hass.config_entries.async_entries(DOMAIN)
    assert len(entries) == 1
    assert entries[0].state is ConfigEntryState.LOADED
    assert entries[0].runtime_data.data is None
    assert forwarded_snapshots == [None]
    _assert_platform_entities_created(hass, entries[0].entry_id)
