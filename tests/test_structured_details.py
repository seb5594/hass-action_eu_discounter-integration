"""Offline regression cases for verified future offers and store metadata."""
from datetime import date, timedelta
import json

import pytest

from custom_components.action_eu_discounter.domain.models import StoreLocation
from custom_components.action_eu_discounter.infrastructure.locale_registry import get_locale
from custom_components.action_eu_discounter.infrastructure.structured_details import (
    enrich_store_from_jsonld, parse_dated_preview,
)

LOCALE = get_locale("de-de")
START = date(2026, 11, 25)


def html(obj):
    return '<script type="application/ld+json">' + json.dumps(obj) + '</script>'


@pytest.mark.parametrize("offset,scope", [(0,None),(7,"next_week"),(14,"week_3"),(21,"week_4"),(28,None)])
def test_preview_requires_explicit_dates_in_four_week_window(offset, scope):
    start = START + timedelta(days=offset)
    obj = {"@type":"Product", "name":"Example", "url":LOCALE.base_url+"p/1234567/example/",
           "offers":{"validFrom":start.isoformat(),"validThrough":(start+timedelta(days=6)).isoformat()}}
    items = parse_dated_preview(LOCALE, html(obj), START)
    assert [item.deal_week_scope for item in items] == ([scope] if scope else [])


@pytest.mark.parametrize("offers", [{}, {"validFrom":"2026-12-02"}, {"validFrom":"2026-12-02","validThrough":"2026-12-12"}])
def test_preview_rejects_missing_or_wrong_dates(offers):
    obj = {"@type":"Product","name":"Example","url":LOCALE.base_url+"p/1234567/example/","offers":offers}
    assert parse_dated_preview(LOCALE,html(obj),START) == []


def test_store_coordinates_must_match():
    store = StoreLocation("1","Store 1","","","","DE",50.0,8.0,LOCALE.base_url+"laden/")
    url = LOCALE.base_url+"laden/example/"
    obj = {"@type":"Store","name":"Example","geo":{"latitude":50.0,"longitude":8.0},
           "address":{"streetAddress":"Main Street 1","postalCode":"12345","addressLocality":"Example"},
           "openingHoursSpecification":[{"dayOfWeek":"Monday","opens":"09:00","closes":"20:00"}]}
    result = enrich_store_from_jsonld(store,url,html(obj))
    assert (result.street,result.postal_code,result.city)==("Main Street 1","12345","Example")
    assert result.opening_hours["Monday"]=="09:00–20:00"
    obj["geo"]["latitude"]=51.0
    assert enrich_store_from_jsonld(store,url,html(obj))==store
