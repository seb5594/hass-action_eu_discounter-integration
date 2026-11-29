"""Regression coverage for independent product-watch selections."""
from itertools import product

import pytest

from custom_components.action_eu_discounter.domain.models import ProductItem, UserAlertProfile
from custom_components.action_eu_discounter.domain.services import match_products_for_profile


@pytest.mark.parametrize("scope,week", list(product(
    ["current_week", "next_week", "current_and_next_week"],
    ["current_week", "next_week", "week_3", "week_4"],
)))
def test_week_filter_does_not_invent_or_include_other_weeks(scope, week):
    item = ProductItem("test item", "https://www.action.com/de-de/p/1234567/test/",
                       is_weekly_deal=True, deal_week_scope=week)
    profile = UserAlertProfile("p", keywords=("test",), deal_scope=scope)
    expected = scope == week or (scope == "current_and_next_week" and week in ("current_week", "next_week"))
    assert bool(match_products_for_profile([item], profile)) == expected


@pytest.mark.parametrize("new,deals", list(product([False, True], repeat=2)))
def test_watch_types_independent(new, deals):
    items = [
        ProductItem("test new", "https://www.action.com/de-de/p/1234567/test/", is_new=True),
        ProductItem("test deal", "https://www.action.com/de-de/p/1234568/test/", is_weekly_deal=True),
    ]
    profile = UserAlertProfile("p", keywords=("test",), include_new_arrivals=new, include_weekly_deals=deals)
    assert len(match_products_for_profile(items, profile)) == int(new) + int(deals)
