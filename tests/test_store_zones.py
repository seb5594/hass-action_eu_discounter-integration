"""Test store-zone coordinates and ownership safeguards."""
from types import SimpleNamespace

from custom_components.action_eu_discounter.domain.store_zones import is_owned_zone, zone_spec


def store(**overrides):
    data = dict(store_id="123", name="Action Test", city="Test", street="Main 1",
                latitude=50.12, longitude=8.67)
    return SimpleNamespace(**(data | overrides))


def test_native_zone_spec():
    spec = zone_spec(store())
    assert spec["name"] == "Action.com Test Main 1 (123)"
    assert spec["radius"] == 75
    assert spec["passive"] is False
    assert spec["icon"] == "mdi:store"


def test_bad_coordinates_are_not_plotted():
    assert zone_spec(store(latitude=float("nan"))) is None
    assert zone_spec(store(longitude=181)) is None
    assert zone_spec(store(latitude=0, longitude=0)) is None


def test_user_modified_zone_is_not_owned():
    spec = zone_spec(store())
    assert is_owned_zone(dict(spec, id="action_test"), spec)
    assert not is_owned_zone(dict(spec, radius=200), spec)
    assert not is_owned_zone(None, spec)
